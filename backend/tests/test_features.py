import hashlib
import hmac
import json
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.agents.models import Agent
from apps.billing.models import Loan, Subscription
from apps.billing.services import (borrow_a_day, expire_subscriptions, get_or_create_subscription, offpeak_boost,
                                   pause_subscription, purchase_period, resume_subscription)
from apps.customers.models import Customer
from apps.hotspot.models import Voucher
from apps.network.models import Incident, RadiusAction, Site
from apps.network.services import coverage_check, detect_offline_sites, diagnose, open_incident, resolve_incident
from apps.notifications.models import Notification
from apps.operations.models import Device, InstallationJob
from apps.payments.matching import ingest_payment
from apps.support.models import Ticket

from .helpers import make_customer, make_plan


class BorrowPauseReferralTests(TestCase):
    def setUp(self):
        self.plan = make_plan()
        self.c = make_customer(wallet=3000)

    def test_borrow_a_day_needs_history_then_repays_from_next_payment(self):
        purchase_period(self.c, self.plan)
        sub = Subscription.objects.get(customer=self.c)
        with self.assertRaises(ValueError):  # only one paid period so far
            borrow_a_day(self.c, now=sub.expires_at - timedelta(hours=2))
        purchase_period(self.c, self.plan)
        sub.refresh_from_db()
        loan = borrow_a_day(self.c, now=sub.expires_at - timedelta(hours=2))
        self.assertEqual(loan.amount, Decimal("50"))  # 1500 / 30 days
        with self.assertRaises(ValueError):  # one loan at a time
            borrow_a_day(self.c, now=sub.expires_at)
        ingest_payment("mpesa_c2b", "LN1", "100", reference=self.c.account_number)
        loan.refresh_from_db()
        self.assertEqual(loan.status, "repaid")
        self.c.refresh_from_db()
        self.assertEqual(self.c.wallet_balance, Decimal("50"))

    def test_pause_keeps_days_and_resume_restores(self):
        now = timezone.now()
        sub = purchase_period(self.c, self.plan, now=now)
        left = sub.expires_at - now
        pause_subscription(self.c, 7, now=now)
        sub.refresh_from_db()
        self.assertEqual(sub.status, "paused")
        self.assertTrue(RadiusAction.objects.filter(action="disable").exists())
        later = now + timedelta(days=3)
        resume_subscription(self.c, now=later)
        sub.refresh_from_db()
        self.assertEqual(sub.status, "active")
        self.assertAlmostEqual((sub.expires_at - later).total_seconds(), left.total_seconds(), delta=2)
        with self.assertRaises(ValueError):
            pause_subscription(self.c, 10, now=later)  # 7 + 10 > 14 days a year

    def test_payment_while_paused_waits_in_wallet(self):
        purchase_period(self.c, self.plan)
        pause_subscription(self.c, 3)
        ingest_payment("mpesa_c2b", "PZ1", "1500", reference=self.c.account_number)
        self.assertEqual(Subscription.objects.get(customer=self.c).status, "paused")

    def test_referral_rewards_both_once(self):
        friend = make_customer(phone="0722333444", name="Akinyi Odhiambo")
        friend.referred_by = self.c
        friend.save()
        get_or_create_subscription(friend, self.plan)
        ingest_payment("mpesa_c2b", "RF1", "1400", reference=friend.account_number)
        self.c.refresh_from_db()
        friend.refresh_from_db()
        self.assertEqual(self.c.wallet_balance, Decimal("3200"))
        self.assertEqual(Subscription.objects.get(customer=friend).status, "active")  # 1400 + 100 welcome
        ingest_payment("mpesa_c2b", "RF2", "1500", reference=friend.account_number)
        self.c.refresh_from_db()
        self.assertEqual(self.c.wallet_balance, Decimal("3200"))

    def test_offpeak_boost_doubles_then_restores(self):
        purchase_period(self.c, self.plan)
        offpeak_boost(True)
        self.assertTrue(RadiusAction.objects.filter(action="coa", payload__rate_limit="6M/20M").exists())
        offpeak_boost(False)
        self.assertTrue(RadiusAction.objects.filter(action="coa", payload__rate_limit="3M/10M").exists())

    def test_safe_browsing_sends_address_list(self):
        api = APIClient()
        api.force_authenticate(self.c.user)
        purchase_period(self.c, self.plan)
        api.patch("/api/me/", {"safe_browsing": True}, format="json")
        self.assertTrue(RadiusAction.objects.filter(payload__address_list="safe-browsing").exists())


class NetworkTests(TestCase):
    def setUp(self):
        self.plan = make_plan()
        self.site = Site.objects.create(name="Kitengela Tower", kind="tower", latitude=-1.4740, longitude=36.9600,
                                        coverage_radius_km=3, last_seen=timezone.now())
        self.c = make_customer(wallet=1500)
        self.c.site = self.site
        self.c.save()
        self.sub = purchase_period(self.c, self.plan)

    def test_coverage(self):
        self.assertTrue(coverage_check(-1.4800, 36.9650)["covered"])
        self.assertFalse(coverage_check(-1.2921, 36.8219)["covered"])  # Nairobi CBD, ~22 km away

    def test_outage_credit_and_notifications(self):
        start = timezone.now() - timedelta(hours=2, minutes=10)
        inc = open_incident([self.site], "Fibre cut", now=start)
        before = Subscription.objects.get(pk=self.sub.pk).expires_at
        resolve_incident(inc)
        after = Subscription.objects.get(pk=self.sub.pk).expires_at
        self.assertEqual(after - before, timedelta(hours=3))
        self.assertTrue(Notification.objects.filter(kind="outage").exists())
        self.assertTrue(Notification.objects.filter(kind="outage_resolved", body__contains="3 free hours").exists())

    def test_silent_site_auto_incident_and_heartbeat_resolves(self):
        Site.objects.filter(pk=self.site.pk).update(last_seen=timezone.now() - timedelta(minutes=10))
        self.assertEqual(detect_offline_sites(), 1)
        self.assertTrue(Incident.objects.filter(auto_detected=True, status="open").exists())
        d = diagnose(self.c)
        self.assertIsNotNone(d["ticket_id"])
        api = APIClient()
        self.assertEqual(api.post("/api/network/heartbeat/", {"latency_ms": 45}, format="json",
                                  HTTP_X_SITE_TOKEN="wrong").status_code, 403)
        r = api.post("/api/network/heartbeat/", {"latency_ms": 45, "load_mbps": 80}, format="json",
                     HTTP_X_SITE_TOKEN=self.site.heartbeat_token)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Incident.objects.get().status, "resolved")

    def test_doctor_all_good(self):
        api = APIClient()
        api.force_authenticate(self.c.user)
        d = api.post("/api/doctor/").json()
        self.assertTrue(all(c["status"] == "ok" for c in d["checks"]))
        self.assertIsNone(d["ticket_id"])

    def test_status_page_public(self):
        r = APIClient().get("/api/status/").json()
        self.assertEqual(r["overall"], "operational")


@override_settings(MPESA={**__import__("django.conf").conf.settings.MPESA, "CALLBACK_TOKEN": "t", "ALLOWED_IPS": []})
class AssistantChannelTests(TestCase):
    def setUp(self):
        self.plan = make_plan()
        make_plan("hs-1d", 50, duration="day", hotspot=True)
        self.c = make_customer(wallet=1500)
        purchase_period(self.c, self.plan)

    def test_assistant_rules_engine_english_and_swahili(self):
        api = APIClient()
        api.force_authenticate(self.c.user)
        r = api.post("/api/assistant/", {"message": "How do I pay?"}, format="json").json()
        self.assertIn(self.c.account_number, r["reply"])
        self.assertEqual(r["actions"][0]["action"], "pay")
        r = api.post("/api/assistant/", {"message": "habari, net iko polepole"}, format="json").json()
        self.assertEqual(r["actions"][0]["action"], "open_doctor")
        r = api.post("/api/assistant/", {"message": "I want to talk to a person"}, format="json").json()
        self.assertTrue(Ticket.objects.filter(customer=self.c).exists())
        self.assertEqual(len(api.get("/api/assistant/").json()), 6)

    def test_ussd_menu_balance_and_fault(self):
        api = APIClient()
        r = api.post("/api/channels/ussd/", {"sessionId": "1", "phoneNumber": "+254712345678", "text": ""})
        self.assertTrue(r.content.decode().startswith("CON"))
        r = api.post("/api/channels/ussd/", {"sessionId": "1", "phoneNumber": "+254712345678", "text": "1"})
        self.assertIn("Basic-Month", r.content.decode())
        r = api.post("/api/channels/ussd/", {"sessionId": "1", "phoneNumber": "+254712345678", "text": "4*2"})
        self.assertIn("Ticket #", r.content.decode())

    @patch("apps.payments.services.DarajaClient")
    def test_ussd_hotspot_for_unregistered_number(self, daraja):
        daraja.return_value.stk_push.return_value = "ws_U1"
        r = APIClient().post("/api/channels/ussd/", {"sessionId": "2", "phoneNumber": "+254700111222", "text": "3*1"})
        self.assertIn("M-Pesa PIN", r.content.decode())

    @patch.dict("os.environ", {"WHATSAPP_APP_SECRET": "wa-secret"})
    def test_whatsapp_signature_required(self):
        body = json.dumps({"entry": [{"changes": [{"value": {"messages": [{"from": "254712345678", "text": {"body": "balance"}}]}}]}]}).encode()
        api = APIClient()
        self.assertEqual(api.post("/api/channels/whatsapp/", body, content_type="application/json",
                                  HTTP_X_HUB_SIGNATURE_256="sha256=bad").status_code, 401)
        sig = "sha256=" + hmac.new(b"wa-secret", body, hashlib.sha256).hexdigest()
        self.assertEqual(api.post("/api/channels/whatsapp/", body, content_type="application/json",
                                  HTTP_X_HUB_SIGNATURE_256=sig).status_code, 200)

    def test_otp_login_and_set_password(self):
        cache.clear()
        api = APIClient()
        with patch("apps.notifications.backends.ConsoleBackend.send") as send:
            api.post("/api/auth/otp/request/", {"phone": "0712345678"}, format="json")
            code = send.call_args[0][1].split()[4].rstrip(".")
        self.assertEqual(api.post("/api/auth/otp/verify/", {"phone": "0712345678", "code": "000000"}, format="json").status_code, 400)
        r = api.post("/api/auth/otp/verify/", {"phone": "0712345678", "code": code, "new_password": "Kilimanjaro-2026"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(api.post("/api/auth/login/", {"phone": "0712345678", "password": "Kilimanjaro-2026"}, format="json").json()["token"])

    @patch("apps.payments.services.DarajaClient")
    def test_pay_for_someone(self, daraja):
        daraja.return_value.stk_push.return_value = "ws_PF"
        api = APIClient()
        look = api.get(f"/api/account-lookup/?account={self.c.account_number}").json()
        self.assertEqual(look["name"], "J**e")
        r = api.post("/api/pay-for/", {"account_number": self.c.account_number, "phone": "0799000111", "amount": 500}, format="json")
        self.assertEqual(r.status_code, 202)


class OpsAgentStaffTests(TestCase):
    def setUp(self):
        self.plan = make_plan()
        self.hs = make_plan("hs-1d", 50, duration="day", hotspot=True)
        self.site = Site.objects.create(name="Core", kind="core")
        self.c = make_customer(wallet=1500)
        self.tech = User.objects.create_user(username="tech1", password="x" * 12, role="technician")

    def test_technician_completes_install_and_internet_switches_on(self):
        Device.objects.create(serial="CPE-001", kind="cpe")
        job = InstallationJob.objects.create(customer=self.c, technician=self.tech, plan=self.plan, site=self.site, status="assigned")
        api = APIClient()
        api.force_authenticate(self.tech)
        self.assertEqual(len(api.get("/api/tech/jobs/").json()), 1)
        other = InstallationJob.objects.create(customer=make_customer("0799000111", "Other"), technician=self.tech)
        r = api.post(f"/api/tech/jobs/{other.pk}/complete/", {"cpe_serial": "NEW-UNIT-1"}, format="multipart")
        self.assertEqual(r.status_code, 200)  # a unit the store hadn't registered is added, not blocked
        self.assertEqual(Device.objects.get(serial="NEW-UNIT-1").status, "installed")
        taken = api.post(f"/api/tech/jobs/{job.pk}/complete/", {"cpe_serial": "NEW-UNIT-1"}, format="multipart")
        self.assertEqual(taken.status_code, 400)  # already installed for someone else
        r = api.post(f"/api/tech/jobs/{job.pk}/complete/", {"cpe_serial": "CPE-001", "signal_dbm": "-58"}, format="multipart")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(Device.objects.get(serial="CPE-001").customer, self.c)
        self.assertEqual(Subscription.objects.get(customer=self.c).status, "active")
        self.c.refresh_from_db()
        self.assertEqual(self.c.site, self.site)

    def test_technicians_only_see_their_jobs(self):
        other = User.objects.create_user(username="tech2", password="x" * 12, role="technician")
        job = InstallationJob.objects.create(customer=self.c, technician=other)
        api = APIClient()
        api.force_authenticate(self.tech)
        self.assertEqual(api.get(f"/api/tech/jobs/{job.pk}/").status_code, 404)

    def test_agent_float_commission_voucher_and_renewal(self):
        u = User.objects.create_user(username="agent1", password="x" * 12, role="agent")
        agent = Agent.objects.create(user=u, business_name="Mama Njeri Shop", float_balance=Decimal("1000"))
        api = APIClient()
        api.force_authenticate(u)
        r = api.post("/api/agent/sell-voucher/", {"plan": "hs-1d"}, format="json").json()
        self.assertEqual(len(r["code"]), 10)
        self.assertEqual(Decimal(str(r["commission"])), Decimal("2.50"))
        get_or_create_subscription(self.c, self.plan)
        self.c.wallet_balance = 0
        self.c.save()
        r = api.post("/api/agent/renew/", {"account_number": self.c.account_number, "amount": 1500}, format="json")
        self.assertEqual(r.status_code, 400)  # 1425 float needed, 952.50 left
        agent.float_balance = Decimal("5000")
        agent.save()
        r = api.post("/api/agent/renew/", {"account_number": self.c.account_number, "amount": 1500}, format="json")
        self.assertEqual(r.json()["status"], "processed")
        self.assertEqual(Subscription.objects.get(customer=self.c).status, "active")

    def test_staff_roles(self):
        support = User.objects.create_user(username="sup", password="x" * 12, role="support")
        api = APIClient()
        api.force_authenticate(support)
        self.assertEqual(api.get("/api/staff/dashboard/").status_code, 200)
        self.assertEqual(api.post(f"/api/staff/customers/{self.c.pk}/credit/", {"amount": 100, "reason": "x"}).status_code, 403)
        self.assertEqual(api.get("/api/staff/audit/").status_code, 403)
        api.force_authenticate(self.c.user)
        self.assertEqual(api.get("/api/staff/dashboard/").status_code, 403)
        admin = User.objects.create_user(username="boss", password="x" * 12, role="owner")
        api.force_authenticate(admin)
        r = api.post(f"/api/staff/customers/{self.c.pk}/credit/", {"amount": 100, "reason": "goodwill"}, format="json")
        self.assertEqual(r.status_code, 200)
        r = api.post("/api/staff/vouchers/batch/", {"plan": "hs-1d", "count": 3}, format="json")
        self.assertEqual(r.content.decode().count("\n"), 4)
        self.assertEqual(Voucher.objects.count(), 3)


class RoamingTests(TestCase):
    def test_subscriber_gets_one_free_roaming_code_per_day(self):
        plan = make_plan()
        make_plan("hs-1d", 50, duration="day", hotspot=True)
        c = make_customer(wallet=1500)
        api = APIClient()
        api.force_authenticate(c.user)
        self.assertEqual(api.post("/api/hotspot/roaming/").status_code, 400)
        purchase_period(c, plan)
        r = api.post("/api/hotspot/roaming/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()["code"]), 10)
        self.assertEqual(api.post("/api/hotspot/roaming/").status_code, 409)


class PauseApprovalTests(TestCase):
    def setUp(self):
        self.plan = make_plan()
        self.c = make_customer(wallet=1500)
        self.sub = purchase_period(self.c, self.plan)
        self.admin = User.objects.create_user(username="adm", password="x" * 12, role="admin")
        self.support = User.objects.create_user(username="sup2", password="x" * 12, role="support")

    def test_customer_requests_admin_approves_then_plan_pauses(self):
        api = APIClient()
        api.force_authenticate(self.c.user)
        r = api.post("/api/billing/pause/", {"days": 7, "start_date": str(timezone.localdate())}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(Subscription.objects.get(pk=self.sub.pk).status, "active")  # nothing until approved
        self.assertEqual(api.post("/api/billing/pause/", {"days": 3}, format="json").status_code, 400)  # one at a time
        rid = r.json()["request"]["id"]
        staff = APIClient()
        staff.force_authenticate(self.support)
        self.assertEqual(len(staff.get("/api/staff/pause-requests/").json()), 1)
        self.assertEqual(staff.post(f"/api/staff/pause-requests/{rid}/decide/", {"decision": "approve"}, format="json").status_code, 403)
        staff.force_authenticate(self.admin)
        self.assertEqual(staff.post(f"/api/staff/pause-requests/{rid}/decide/", {"decision": "approve"}, format="json").status_code, 200)
        self.assertEqual(Subscription.objects.get(pk=self.sub.pk).status, "paused")
        self.assertEqual(api.get("/api/billing/pause/").json()["request"]["status"], "active")

    def test_future_start_and_rejection(self):
        from apps.billing.services import decide_pause, request_pause, start_due_pauses
        start = timezone.localdate() + timedelta(days=3)
        req = request_pause(self.c, 5, start)
        decide_pause(req, True, self.admin)
        self.assertEqual(Subscription.objects.get(pk=self.sub.pk).status, "active")
        start_due_pauses(now=timezone.now() + timedelta(days=3, hours=1))
        self.assertEqual(Subscription.objects.get(pk=self.sub.pk).status, "paused")
        c2 = make_customer(phone="0711999888", name="Peter Kamau", wallet=1500)
        purchase_period(c2, self.plan)
        r2 = request_pause(c2, 4, timezone.localdate())
        decide_pause(r2, False, self.admin, "Please call us first")
        self.assertTrue(Notification.objects.filter(customer=c2, kind="pause_rejected", body__contains="call us").exists())


class HotspotDataTests(TestCase):
    def setUp(self):
        from apps.plans.models import Plan
        self.pkg = Plan.objects.create(name="Quick 10", code="hs-10", download_mbps=2, upload_mbps=1, duration="hour",
                                       duration_count=1, price=10, data_cap_mb=100, is_hotspot=True)

    def test_code_locked_to_first_device_with_data_limit(self):
        from apps.hotspot.services import create_voucher, redeem_voucher
        v, code = create_voucher(self.pkg, buyer_phone="254711000111")
        redeem_voucher(code, "aa-bb-cc-dd-ee-01")
        v.refresh_from_db()
        self.assertEqual(v.mac_address, "AA:BB:CC:DD:EE:01")
        rad = RadiusAction.objects.filter(action="upsert").last()
        self.assertEqual(rad.payload["data_limit_mb"], 100)
        self.assertEqual(rad.payload["lock_mac"], "AA:BB:CC:DD:EE:01")
        with self.assertRaises(ValueError):
            redeem_voucher(code, "AA:BB:CC:DD:EE:02")  # sharing blocked
        redeem_voucher(code, "AA:BB:CC:DD:EE:01")  # same phone reconnects fine

    def test_low_data_then_finished_alerts_once_each(self):
        from apps.hotspot.services import apply_voucher_usage, create_voucher, redeem_voucher
        v, code = create_voucher(self.pkg, buyer_phone="254711000111")
        redeem_voucher(code, "AA:BB:CC:DD:EE:03")
        with patch("apps.notifications.backends.ConsoleBackend.send") as send:
            v.refresh_from_db()
            apply_voucher_usage(v, 50)
            self.assertEqual(send.call_count, 0)
            apply_voucher_usage(v, 85)
            apply_voucher_usage(v, 90)
            self.assertEqual(send.call_count, 1)
            self.assertIn("15 MB left", send.call_args[0][1])
            apply_voucher_usage(v, 100)
            self.assertEqual(send.call_count, 2)
            self.assertIn("finished", send.call_args[0][1])
        v.refresh_from_db()
        self.assertEqual(v.status, "used_up")
        with self.assertRaises(ValueError):
            redeem_voucher(code, "AA:BB:CC:DD:EE:03")
        s = APIClient().get("/api/hotspot/session/?mac=AA:BB:CC:DD:EE:03").json()
        self.assertEqual(s["status"], "used_up")
        self.assertEqual(s["remaining_mb"], 0)

    def test_session_running_low_flag(self):
        from apps.hotspot.services import apply_voucher_usage, create_voucher, redeem_voucher
        v, code = create_voucher(self.pkg)
        redeem_voucher(code, "AA:BB:CC:DD:EE:04")
        v.refresh_from_db()
        apply_voucher_usage(v, 82)
        s = APIClient().get("/api/hotspot/session/?mac=AA:BB:CC:DD:EE:04").json()
        self.assertTrue(s["active"])
        self.assertTrue(s["running_low"])
        self.assertEqual(s["remaining_mb"], 18)


class PasswordResetAndSettingsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.c = make_customer()
        self.c.email = "jane@example.com"
        self.c.save()
        self.c.user.email = "jane@example.com"
        self.c.user.save()

    def _code_from(self, text):
        import re
        return re.search(r"\b(\d{6})\b", text).group(1)

    def test_reset_by_sms(self):
        api = APIClient()
        with patch("apps.notifications.backends.ConsoleBackend.send") as sms:
            r = api.post("/api/auth/reset/request/", {"identifier": "0712345678", "channel": "sms"}, format="json")
            code = self._code_from(sms.call_args[0][1])
        self.assertIn("If that account exists", r.json()["detail"])
        self.assertEqual(api.post("/api/auth/reset/confirm/", {"identifier": "0712345678", "code": "000000", "new_password": "Nairobi-Sunrise-77"}, format="json").status_code, 400)
        with patch("apps.notifications.backends.ConsoleBackend.send") as sms:
            r = api.post("/api/auth/reset/confirm/", {"identifier": "0712345678", "code": code, "new_password": "Nairobi-Sunrise-77"}, format="json")
            self.assertIn("password was just changed", sms.call_args[0][1])  # confirmation on the same channel
        self.assertEqual(r.status_code, 200)
        self.assertTrue(api.post("/api/auth/login/", {"phone": "0712345678", "password": "Nairobi-Sunrise-77"}, format="json").json()["token"])

    def test_reset_by_email_signs_out_other_devices(self):
        from django.core import mail
        from rest_framework.authtoken.models import Token
        old = Token.objects.create(user=self.c.user)
        api = APIClient()
        api.post("/api/auth/reset/request/", {"identifier": "JANE@example.com", "channel": "email"}, format="json")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["jane@example.com"])
        code = self._code_from(mail.outbox[0].body)
        r = api.post("/api/auth/reset/confirm/", {"identifier": "jane@example.com", "code": code, "new_password": "Mombasa-Tides-2026"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn("password was changed", mail.outbox[1].subject)
        self.assertFalse(Token.objects.filter(key=old.key).exists())

    def test_unknown_account_gets_same_answer(self):
        r = APIClient().post("/api/auth/reset/request/", {"identifier": "nobody@example.com", "channel": "email"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertIn("If that account exists", r.json()["detail"])

    def test_business_settings_change_behaviour(self):
        from apps.staff.config import cfg
        admin = User.objects.create_user(username="boss2", password="x" * 12, role="admin")
        support = User.objects.create_user(username="sup3", password="x" * 12, role="support")
        api = APIClient()
        api.force_authenticate(support)
        self.assertEqual(api.get("/api/staff/settings/").status_code, 200)
        self.assertEqual(api.put("/api/staff/settings/", {"grace_hours": 2}, format="json").status_code, 403)
        api.force_authenticate(admin)
        r = api.put("/api/staff/settings/", {"grace_hours": 2, "support_phone": "0700123456", "max_pause_days": 10}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(cfg().grace_hours, 2)
        self.assertEqual(APIClient().get("/api/public/settings/").json()["support_phone"], "0700123456")
        self.assertEqual(api.put("/api/staff/settings/", {"low_data_percent": 20}, format="json").status_code, 400)
        plan = make_plan()
        self.c.adjust_wallet(plan.price, "payment")
        purchase_period(self.c, plan)
        from apps.billing.services import request_pause
        with self.assertRaises(ValueError):
            request_pause(self.c, 14, timezone.localdate())  # now capped at 10

    def test_customer_updates_name_and_email(self):
        api = APIClient()
        api.force_authenticate(self.c.user)
        r = api.patch("/api/me/", {"full_name": "Jane W. Kamau", "email": "jane.k@example.com"}, format="json")
        self.assertEqual(r.json()["full_name"], "Jane W. Kamau")
        self.c.user.refresh_from_db()
        self.assertEqual(self.c.user.email, "jane.k@example.com")
