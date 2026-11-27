"""Shared portal login, bank claim review, messages, Wi-Fi codes, reports, search."""
from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.agents.models import Agent
from apps.billing.services import get_or_create_subscription
from apps.hotspot.models import Voucher
from apps.hotspot.services import create_voucher
from apps.notifications.models import Notification
from apps.payments.models import PaymentClaim

from .helpers import make_customer, make_plan


class PortalLoginTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_portals_listed_per_account(self):
        boss = User.objects.create_user(username="boss", password="x" * 12, role="owner")
        Agent.objects.create(user=boss, business_name="Shop")
        tech = User.objects.create_user(username="kev", password="x" * 12, role="technician")
        api = APIClient()
        self.assertEqual(api.post("/api/auth/login/", {"username": "boss", "password": "x" * 12}, format="json").json()["portals"],
                         ["admin", "technician", "agent"])
        self.assertEqual(api.post("/api/auth/login/", {"username": "kev", "password": "x" * 12}, format="json").json()["portals"], ["technician"])
        make_customer()
        r = api.post("/api/auth/login/", {"phone": "0712345678", "password": "Str0ng-pass-123"}, format="json").json()
        self.assertEqual(r["portals"], ["customer"])


class AdminToolTests(TestCase):
    def setUp(self):
        cache.clear()
        self.plan = make_plan()
        self.fast = make_plan("fast-month", price=2500, down=40)
        self.c = make_customer()
        get_or_create_subscription(self.c, self.plan)
        self.admin = User.objects.create_user(username="boss", password="x" * 12, role="admin")
        self.api = APIClient()
        self.api.force_authenticate(self.admin)

    def test_confirm_and_decline_bank_claims(self):
        a = PaymentClaim.objects.create(customer=self.c, txn_id="FT1234", amount=Decimal("1500"))
        b = PaymentClaim.objects.create(customer=self.c, txn_id="FT9999", amount=Decimal("1500"))
        self.assertEqual(len(self.api.get("/api/staff/claims/").json()), 2)
        self.assertEqual(self.api.post(f"/api/staff/claims/{a.pk}/", {"action": "verify"}, format="json").status_code, 200)
        a.refresh_from_db()
        self.c.refresh_from_db()
        self.assertEqual(a.status, "verified")
        self.assertEqual(self.c.subscription.status, "active")
        self.api.post(f"/api/staff/claims/{b.pk}/", {"action": "reject", "reason": "Not on statement"}, format="json")
        b.refresh_from_db()
        self.assertEqual(b.status, "rejected")
        self.assertTrue(Notification.objects.filter(customer=self.c, kind="claim_rejected").exists())
        self.assertEqual(self.api.post(f"/api/staff/claims/{a.pk}/", {"action": "verify"}, format="json").status_code, 404)

    def test_broadcast_change_plan_message_and_extra(self):
        make_customer("0722000000", "Other Person")
        self.assertEqual(self.api.get("/api/staff/broadcast/?audience=all").json()["count"], 2)
        self.assertEqual(self.api.get(f"/api/staff/broadcast/?audience=plan:{self.plan.code}").json()["count"], 1)
        self.assertEqual(self.api.post("/api/staff/broadcast/", {"audience": "all", "message": "Maintenance tonight"}, format="json").json()["sent"], 2)
        r = self.api.post(f"/api/staff/customers/{self.c.pk}/change-plan/", {"plan": "fast-month"}, format="json")
        self.assertEqual(r.json()["plan"], self.fast.name)
        self.api.post(f"/api/staff/customers/{self.c.pk}/message/", {"message": "Hello from support"}, format="json")
        x = self.api.get(f"/api/staff/customers/{self.c.pk}/extra/").json()
        self.assertEqual(len(x["usage"]), 30)
        self.assertTrue(any(m["body"] == "Hello from support" for m in x["messages"]))

    def test_wifi_codes_reports_search(self):
        hs = make_plan("hs-10", price=10, hotspot=True, duration="hour")
        v, code = create_voucher(hs, buyer_phone="254711000111")
        v.mac_address = "AA:BB:CC:DD:EE:FF"
        v.save()
        found = self.api.get(f"/api/staff/wifi-codes/?q={code[-4:]}").json()["vouchers"]
        self.assertEqual(found[0]["id"], v.pk)
        self.assertEqual(len(self.api.get("/api/staff/wifi-codes/?q=0711000111").json()["vouchers"]), 1)
        self.api.post("/api/staff/wifi-codes/", {"id": v.pk, "action": "unlock"}, format="json")
        self.api.post("/api/staff/wifi-codes/", {"id": v.pk, "action": "revoke"}, format="json")
        v.refresh_from_db()
        self.assertEqual((v.mac_address, v.status), ("", "revoked"))
        for kind in ("payments", "customers", "vouchers", "agent-sales"):
            r = self.api.get(f"/api/staff/reports/{kind}/")
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r["Content-Type"], "text/csv")
        self.assertIn(self.c.account_number, self.api.get("/api/staff/reports/customers/").content.decode())
        self.assertEqual(self.api.get("/api/staff/search/?q=Jane").json()["results"][0]["type"], "Customer")
        support = User.objects.create_user(username="sup", password="x" * 12, role="support")
        self.api.force_authenticate(support)
        self.assertEqual(self.api.get("/api/staff/reports/payments/").status_code, 403)
