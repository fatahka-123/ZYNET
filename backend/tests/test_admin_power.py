from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.agents.models import Agent
from apps.billing.services import get_or_create_subscription, purchase_period
from apps.customers.models import Customer
from apps.hotspot.models import Voucher
from apps.network.models import LiveSession, Site
from apps.network.services import detect_offline_sites, noc_snapshot, record_heartbeat, record_session_sample
from apps.operations.models import InstallationJob
from apps.payments.matching import ingest_payment
from apps.payments.models import PaymentRequest
from apps.staff.models import Alert, BusinessSettings

from .helpers import make_customer, make_plan


class PeopleTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_user(username="admin1", password="x" * 12, role="admin", phone="254700000099")
        self.api = APIClient()
        self.api.force_authenticate(self.admin)
        self.plan = make_plan()

    def test_register_and_delete_customer_without_history(self):
        r = self.api.post("/api/staff/register-customer/", {"full_name": "Grace Achieng", "phone": "0722111000", "plan": self.plan.code}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        c = Customer.objects.get(pk=r.json()["id"])
        self.assertEqual(c.subscription.plan, self.plan)
        self.assertEqual(self.api.post("/api/staff/register-customer/", {"full_name": "X", "phone": "0722111000"}, format="json").status_code, 400)
        r = self.api.delete(f"/api/staff/customers/{c.pk}/delete/")
        self.assertEqual(r.json()["mode"], "deleted")
        self.assertFalse(Customer.objects.filter(pk=c.pk).exists())

    def test_delete_customer_with_payments_closes_but_keeps_money_records(self):
        c = make_customer(wallet=0)
        ingest_payment("mpesa_c2b", "KEEP1", "500", reference=c.account_number)
        r = self.api.delete(f"/api/staff/customers/{c.pk}/delete/")
        self.assertEqual(r.json()["mode"], "closed")
        c.refresh_from_db()
        self.assertEqual(c.full_name, "Closed account")
        self.assertFalse(c.user.is_active)
        self.assertEqual(c.payments.count(), 1)

    def test_only_admins_delete(self):
        support = User.objects.create_user(username="s1", password="x" * 12, role="support")
        c = make_customer()
        api = APIClient()
        api.force_authenticate(support)
        self.assertEqual(api.delete(f"/api/staff/customers/{c.pk}/delete/").status_code, 403)

    def test_team_add_and_remove_technician_unassigns_jobs(self):
        r = self.api.post("/api/staff/team/", {"username": "kevin", "name": "Kevin Mwangi", "phone": "0733000111", "role": "technician"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        tech = User.objects.get(username="kevin")
        job = InstallationJob.objects.create(customer=make_customer(), technician=tech, status="assigned")
        self.assertEqual(self.api.delete("/api/staff/team/kevin/").status_code, 200)
        tech.refresh_from_db()
        job.refresh_from_db()
        self.assertFalse(tech.is_active)
        self.assertIsNone(job.technician)
        self.assertEqual(self.api.delete("/api/staff/team/admin1/").status_code, 400)  # can't remove yourself
        self.assertEqual(self.api.post("/api/staff/team/", {"username": "x", "phone": "0733000112", "role": "owner"}, format="json").status_code, 400)

    def test_agent_removed(self):
        u = User.objects.create_user(username="ag", password="x" * 12, role="agent")
        a = Agent.objects.create(user=u, business_name="Duka", float_balance=300)
        r = self.api.delete(f"/api/staff/agents/{a.pk}/remove/")
        self.assertEqual(Decimal(str(r.json()["float_to_refund"])), Decimal("300"))
        u.refresh_from_db()
        self.assertFalse(u.is_active)


class AlertsAndNocTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_user(username="admin2", password="x" * 12, role="admin", phone="254700000098")
        self.site = Site.objects.create(name="Tower East", kind="tower", capacity_mbps=100, last_seen=timezone.now())

    def test_offline_site_raises_critical_alert_sms_and_recovery_resolves(self):
        Site.objects.filter(pk=self.site.pk).update(last_seen=timezone.now() - timedelta(minutes=10))
        with patch("apps.notifications.backends.ConsoleBackend.send") as sms:
            detect_offline_sites()
            self.assertTrue(any(c[0][0] == "254700000098" and "offline" in c[0][1] for c in sms.call_args_list))
        a = Alert.objects.get(kind="site_offline")
        self.assertEqual(a.severity, "critical")
        record_heartbeat(Site.objects.get(pk=self.site.pk), {"latency_ms": 40})
        a.refresh_from_db()
        self.assertEqual(a.status, "resolved")

    def test_busy_and_poor_uplink_and_battery_alerts(self):
        record_heartbeat(self.site, {"load_mbps": 95, "latency_ms": 300, "packet_loss_pct": 9, "battery_percent": 15, "power_source": "battery"})
        kinds = set(Alert.objects.values_list("kind", flat=True))
        self.assertTrue({"site_busy", "poor_uplink", "low_battery"} <= kinds)
        record_heartbeat(self.site, {"load_mbps": 96})
        self.assertEqual(Alert.objects.get(kind="site_busy").count, 2)  # repeats don't spam

    def test_unmatched_payment_alert_and_ack_api(self):
        ingest_payment("bank", "UNM1", "999", reference="nothing")
        a = Alert.objects.get(kind="payment_unmatched")
        api = APIClient()
        api.force_authenticate(self.admin)
        self.assertEqual(api.get("/api/staff/alerts/").json()["counts"]["open"], 1)
        api.post(f"/api/staff/alerts/{a.pk}/", {"action": "acknowledge"}, format="json")
        a.refresh_from_db()
        self.assertEqual(a.status, "acknowledged")

    def test_brute_force_alert(self):
        api = APIClient()
        for _ in range(10):
            api.post("/api/auth/login/", {"phone": "0712345678", "password": "wrong-password"}, format="json")
        self.assertTrue(Alert.objects.filter(kind="brute_force", severity="critical").exists())

    def test_noc_snapshot_speeds(self):
        plan = make_plan()
        c = make_customer(wallet=1500)
        c.site = self.site
        c.save()
        sub = purchase_period(c, plan)
        t0 = timezone.now()
        record_session_sample(sub.pppoe_username, 0, 0, t0, ip="100.64.0.10", sub=sub)
        record_session_sample(sub.pppoe_username, 75_000_000, 7_500_000, t0 + timedelta(seconds=60), sub=sub)
        snap = noc_snapshot()
        self.assertEqual(snap["totals"]["home_online"], 1)
        self.assertAlmostEqual(snap["sessions"][0]["down_mbps"], 10.0, delta=0.1)
        self.assertEqual(snap["sites"][0]["online_now"], 1)
        api = APIClient()
        api.force_authenticate(self.admin)
        self.assertEqual(api.get("/api/staff/noc/").status_code, 200)


class InnovationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.cheap = make_plan("hs-10", 10, down=2, duration="hour", hotspot=True)
        self.day = make_plan("hs-50", 50, down=5, duration="day", hotspot=True)

    def test_loyalty_every_third_purchase_free(self):
        BusinessSettings.objects.update_or_create(pk=1, defaults={"loyalty_every": 3})
        with patch("apps.notifications.backends.ConsoleBackend.send") as sms:
            for i in range(3):
                ingest_payment("mpesa_c2b", f"L{i}", "50", payer_phone="0711222333", reference="HOTSPOT")
            self.assertTrue(any("free" in c[0][1] for c in sms.call_args_list))
        self.assertEqual(Voucher.objects.filter(sold_via="loyalty").count(), 1)

    def test_happy_hour_price(self):
        from apps.hotspot.services import hotspot_price
        BusinessSettings.objects.update_or_create(pk=1, defaults={"happy_hour_discount": 50, "happy_hour_start": 0, "happy_hour_end": 23})
        night = timezone.localtime().replace(hour=2)
        self.assertEqual(hotspot_price(self.day, night), Decimal("25"))
        self.assertEqual(hotspot_price(self.day, night.replace(hour=23, minute=30)), Decimal("50"))

    @patch("apps.payments.services.DarajaClient")
    def test_gift_code_goes_to_friend(self, daraja):
        daraja.return_value.stk_push.return_value = "ws_G1"
        r = APIClient().post("/api/hotspot/buy/", {"phone": "0711000111", "plan": "hs-50", "send_to": "0722000222"}, format="json")
        self.assertEqual(r.status_code, 202, r.content)
        cb = {"Body": {"stkCallback": {"CheckoutRequestID": "ws_G1", "ResultCode": 0, "ResultDesc": "ok",
              "CallbackMetadata": {"Item": [{"Name": "Amount", "Value": 50}, {"Name": "MpesaReceiptNumber", "Value": "G1"},
                                            {"Name": "PhoneNumber", "Value": 254711000111}]}}}}
        from django.test import override_settings
        from django.conf import settings
        with override_settings(MPESA={**settings.MPESA, "CALLBACK_TOKEN": "t", "ALLOWED_IPS": []}), \
                patch("apps.notifications.backends.ConsoleBackend.send") as sms:
            APIClient().post("/api/payments/mpesa/stk/callback/t/", cb, format="json")
            to = [c[0][0] for c in sms.call_args_list]
        self.assertIn("254722000222", to)  # friend gets the code
        self.assertIn("254711000111", to)  # payer gets a 'gift sent' note
        self.assertEqual(Voucher.objects.get().buyer_phone, "254722000222")

    def test_suggestion_upsizes_when_running_out(self):
        from apps.hotspot.services import create_voucher, suggest_package
        for _ in range(3):
            v, _ = create_voucher(self.cheap, buyer_phone="254711999000")
            v.status = "used_up"
            v.save()
        self.assertEqual(suggest_package("0711999000")["plan"], "hs-50")

    def test_coverage_request(self):
        r = APIClient().post("/api/coverage/request/", {"name": "Ali", "phone": "0711555666", "lat": -1.5, "lng": 37.0, "area": "Isinya"}, format="json")
        self.assertEqual(r.status_code, 201)
        admin = User.objects.create_user(username="a3", password="x" * 12, role="admin")
        api = APIClient()
        api.force_authenticate(admin)
        self.assertEqual(api.get("/api/staff/coverage-demand/").json()["areas"][0]["count"], 1)

    def test_auto_assign_least_busy_technician(self):
        from apps.operations.services import auto_assign
        t1 = User.objects.create_user(username="t1", password="x" * 12, role="technician", phone="254700111001")
        t2 = User.objects.create_user(username="t2", password="x" * 12, role="technician", phone="254700111002")
        c = make_customer()
        InstallationJob.objects.create(customer=c, technician=t1, status="assigned")
        job = InstallationJob.objects.create(customer=c)
        self.assertEqual(auto_assign(job), t2)
