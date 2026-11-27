"""Agent app, technician app, auto top-up, sponsored Wi-Fi and equipment instalments."""
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.conf import settings
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.agents.models import Agent, AgentSale
from apps.billing.models import EquipmentPlan
from apps.billing.services import collect_instalments, create_equipment_plan, get_or_create_subscription
from apps.hotspot.models import Sponsorship, Voucher
from apps.hotspot.services import apply_voucher_usage, create_voucher
from apps.network.models import LiveSession
from apps.operations.models import InstallationJob
from apps.payments.models import PaymentRequest

from .helpers import make_customer, make_plan

MPESA = {**settings.MPESA, "CALLBACK_TOKEN": "t", "ALLOWED_IPS": []}


def stk_paid(checkout, amount, receipt, phone=254711000111):
    cb = {"Body": {"stkCallback": {"CheckoutRequestID": checkout, "ResultCode": 0, "ResultDesc": "ok",
          "CallbackMetadata": {"Item": [{"Name": "Amount", "Value": amount}, {"Name": "MpesaReceiptNumber", "Value": receipt},
                                        {"Name": "PhoneNumber", "Value": phone}]}}}}
    with override_settings(MPESA=MPESA):
        return APIClient().post("/api/payments/mpesa/stk/callback/t/", cb, format="json")


class AgentAppTests(TestCase):
    def setUp(self):
        cache.clear()
        self.plan = make_plan()
        make_plan("hs-50", price=50, hotspot=True, duration="day")
        self.u = User.objects.create_user(username="agent1", password="x" * 12, role="agent", phone="254700100200")
        self.agent = Agent.objects.create(user=self.u, business_name="Duka", float_balance=Decimal("5000"))
        self.api = APIClient()
        self.api.force_authenticate(self.u)

    def test_lookup_renew_customers_and_statement(self):
        c = make_customer()
        get_or_create_subscription(c, self.plan)
        r = self.api.get(f"/api/agent/lookup/?q={c.account_number}").json()
        self.assertEqual(r["name"], c.full_name)
        self.assertIn("***", r["phone"])  # masked for agents
        self.assertEqual(self.api.get("/api/agent/lookup/?q=0712345678").json()["account_number"], c.account_number)
        self.assertEqual(self.api.get("/api/agent/lookup/?q=ZN999999").status_code, 404)
        self.api.post("/api/agent/renew/", {"account_number": c.account_number, "amount": 1500}, format="json")
        self.api.post("/api/agent/sell-voucher/", {"plan": "hs-50"}, format="json")
        reg = self.api.post("/api/agent/register/", {"full_name": "New Person", "phone": "0733000111"}, format="json")
        self.assertEqual(reg.status_code, 201)
        mine = {r["account_number"] for r in self.api.get("/api/agent/customers/").json()}
        self.assertEqual(mine, {c.account_number, reg.json()["account_number"]})
        st = self.api.get("/api/agent/sales/?days=7").json()
        self.assertEqual(st["totals"]["count"], 3)
        self.assertEqual(Decimal(str(st["totals"]["commission"])), Decimal("77.50"))
        self.assertEqual(len(st["daily"]), 7)
        me = self.api.get("/api/agent/me/").json()
        self.assertEqual(me["today"]["count"], 3)

    @patch("apps.payments.services.DarajaClient")
    def test_float_topup_by_mpesa(self, daraja):
        daraja.return_value.stk_push.return_value = "ws_F1"
        self.assertEqual(self.api.post("/api/agent/float/", {"amount": 50}, format="json").status_code, 400)
        r = self.api.post("/api/agent/float/", {"amount": 2000}, format="json")
        self.assertEqual(r.status_code, 202)
        self.assertEqual(PaymentRequest.objects.get().phone, "254700100200")
        stk_paid("ws_F1", 2000, "FL1", 254700100200)
        self.agent.refresh_from_db()
        self.assertEqual(self.agent.float_balance, Decimal("7000"))
        self.assertEqual(self.api.get(f"/api/agent/float/?ref={r.json()['reference']}").json()["status"], "paid")
        self.assertTrue(AgentSale.objects.filter(kind="float_topup", amount=2000).exists())


class TechAppTests(TestCase):
    def setUp(self):
        self.c = make_customer()
        self.t1 = User.objects.create_user(username="t1", password="x" * 12, role="technician")
        self.t2 = User.objects.create_user(username="t2", password="x" * 12, role="technician")

    def test_pool_claim_once_and_live_check(self):
        job = InstallationJob.objects.create(customer=self.c)
        a, b = APIClient(), APIClient()
        a.force_authenticate(self.t1)
        b.force_authenticate(self.t2)
        self.assertEqual(len(a.get("/api/tech/jobs/?view=pool").json()), 1)
        self.assertEqual(a.post(f"/api/tech/jobs/{job.pk}/claim/").status_code, 200)
        self.assertEqual(b.post(f"/api/tech/jobs/{job.pk}/claim/").status_code, 409)
        self.assertEqual(a.get("/api/tech/summary/").json()["open"], 1)
        self.assertFalse(a.get(f"/api/tech/jobs/{job.pk}/live/").json()["online"])
        now = timezone.now()
        LiveSession.objects.create(username="zn1", customer=self.c, started_at=now, updated_at=now, rate_down_kbps=9500)
        live = a.get(f"/api/tech/jobs/{job.pk}/live/").json()
        self.assertTrue(live["online"])
        self.assertEqual(live["down_mbps"], 9.5)
        self.assertEqual(b.get(f"/api/tech/jobs/{job.pk}/live/").status_code, 404)


class InnovationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.hs = make_plan("hs-100", price=100, hotspot=True, duration="day")
        self.hs.data_cap_mb = 1000
        self.hs.save()

    @patch("apps.payments.services.DarajaClient")
    def test_auto_topup_prompts_and_prelocks_next_code(self, daraja):
        daraja.return_value.stk_push.side_effect = ["ws_A1", "ws_A2"]
        r = APIClient().post("/api/hotspot/buy/", {"phone": "0711000111", "plan": "hs-100", "auto_topup": True}, format="json")
        self.assertEqual(r.status_code, 202)
        stk_paid("ws_A1", 100, "A1")
        v = Voucher.objects.get()
        self.assertTrue(v.auto_topup)
        v.status, v.mac_address, v.expires_at = "active", "AA:BB:CC:DD:EE:FF", timezone.now() + timedelta(hours=20)
        v.save()
        apply_voucher_usage(v, 950)
        apply_voucher_usage(v, 960)  # only one prompt
        self.assertEqual(PaymentRequest.objects.filter(renews_voucher=v).count(), 1)
        stk_paid("ws_A2", 100, "A2")
        nxt = Voucher.objects.exclude(pk=v.pk).get()
        self.assertEqual(nxt.mac_address, "AA:BB:CC:DD:EE:FF")
        self.assertEqual(nxt.sold_via, "auto_topup")

    def test_sponsored_wifi_once_per_day_and_budget(self):
        today = timezone.localdate()
        sp = Sponsorship.objects.create(name="Mama Mboga Supplies", message="Fresh veg daily", plan=self.hs, max_claims=2,
                                        starts_on=today, ends_on=today)
        api = APIClient()
        offer = api.get("/api/hotspot/sponsored/").json()
        self.assertEqual(offer["name"], "Mama Mboga Supplies")
        with patch("apps.notifications.backends.ConsoleBackend.send") as sms:
            self.assertEqual(api.post("/api/hotspot/sponsored/claim/", {"id": sp.pk, "phone": "0711000111"}, format="json").status_code, 200)
            self.assertIn("Free Zynet Wi-Fi", sms.call_args[0][1])
        self.assertEqual(api.post("/api/hotspot/sponsored/claim/", {"id": sp.pk, "phone": "0711000111"}, format="json").status_code, 400)
        api.post("/api/hotspot/sponsored/claim/", {"id": sp.pk, "phone": "0722000222"}, format="json")
        sp.refresh_from_db()
        self.assertFalse(sp.is_active)  # budget used
        self.assertEqual(api.get("/api/hotspot/sponsored/").json(), {})
        self.assertEqual(Voucher.objects.filter(sponsor=sp).count(), 2)

    def test_equipment_instalments(self):
        c = make_customer(wallet=0)
        today = timezone.localdate()
        ep = create_equipment_plan(c, "Wi-Fi 6 router", 6000, 3, deposit=1500, today=today)
        self.assertEqual(ep.monthly, Decimal("1500"))
        self.assertEqual(collect_instalments(today=ep.next_due), 0)  # wallet empty: reminder only
        ep.refresh_from_db()
        self.assertEqual(ep.reminded_for, ep.next_due)
        c.wallet_balance = Decimal("5000")
        c.save()
        for _ in range(3):
            ep.refresh_from_db()
            collect_instalments(today=ep.next_due)
        ep.refresh_from_db()
        self.assertEqual(ep.status, EquipmentPlan.Status.PAID)
        c.refresh_from_db()
        self.assertEqual(c.wallet_balance, Decimal("500"))
        api = APIClient()
        api.force_authenticate(c.user)
        self.assertEqual(api.get("/api/me/equipment/").json()[0]["progress"], 100)

    def test_staff_creates_plan_and_sponsor(self):
        admin = User.objects.create_user(username="boss", password="x" * 12, role="admin")
        c = make_customer()
        api = APIClient()
        api.force_authenticate(admin)
        r = api.post(f"/api/staff/customers/{c.pk}/equipment/", {"item": "Outdoor unit", "total": 4500, "months": 3}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(api.get("/api/staff/equipment/").json()["active"], 1)
        today = timezone.localdate().isoformat()
        r = api.post("/api/staff/sponsors/", {"name": "Shop", "message": "Hi", "plan": "hs-100", "starts_on": today, "ends_on": today}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
