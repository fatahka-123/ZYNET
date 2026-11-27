import hashlib
import hmac
import json
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.billing.models import Subscription
from apps.customers.models import PayerAlias
from apps.network.models import RadiusAction
from apps.payments.matching import find_account_number, ingest_payment
from apps.payments.models import Payment, PaymentRequest

from .helpers import make_customer, make_plan

TOKEN = "test-token"


@override_settings(MPESA={**__import__("django.conf").conf.settings.MPESA, "CALLBACK_TOKEN": TOKEN, "ALLOWED_IPS": []},
                   BANK_WEBHOOK_SECRET="bank-secret", CARD_WEBHOOK_SECRET="card-secret")
class PaymentTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()  # rate-limit counters must not leak between tests
        self.plan = make_plan()
        self.customer = make_customer()
        self.api = APIClient()

    def c2b(self, txn="QK1", amount="1500", ref=None, phone="254700000001"):
        body = {"TransID": txn, "TransAmount": amount, "MSISDN": phone,
                "BillRefNumber": ref if ref is not None else self.customer.account_number, "FirstName": "JANE"}
        return self.api.post(f"/api/payments/mpesa/c2b/confirmation/{TOKEN}/", body, format="json")

    def test_account_number_parsing_is_tolerant(self):
        self.assertEqual(find_account_number("pay zn 1042 thanks"), "ZN1042")
        self.assertEqual(find_account_number("ZN-1042"), "ZN1042")
        self.assertIsNone(find_account_number("XZN1042"))

    def test_paybill_payment_activates_service_automatically(self):
        from apps.billing.services import get_or_create_subscription
        get_or_create_subscription(self.customer, self.plan)
        r = self.c2b()
        self.assertEqual(r.status_code, 200)
        sub = Subscription.objects.get(customer=self.customer)
        self.assertEqual(sub.status, "active")
        self.assertTrue(RadiusAction.objects.filter(username=sub.pppoe_username, action="upsert").exists())
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.wallet_balance, 0)

    def test_duplicate_callback_credits_only_once(self):
        self.c2b(txn="DUP1", amount="700")
        self.c2b(txn="DUP1", amount="700")
        self.assertEqual(Payment.objects.filter(provider_txn_id="DUP1").count(), 1)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.wallet_balance, Decimal("700"))

    def test_bad_callback_token_rejected(self):
        r = self.api.post("/api/payments/mpesa/c2b/confirmation/wrong/", {"TransID": "X", "TransAmount": "1"}, format="json")
        self.assertEqual(r.status_code, 403)
        self.assertFalse(Payment.objects.exists())

    def test_c2b_validation_rejects_unknown_accounts(self):
        ok = self.api.post(f"/api/payments/mpesa/c2b/validation/{TOKEN}/", {"BillRefNumber": self.customer.account_number}, format="json")
        bad = self.api.post(f"/api/payments/mpesa/c2b/validation/{TOKEN}/", {"BillRefNumber": "ZN9999"}, format="json")
        self.assertEqual(ok.json()["ResultCode"], "0")
        self.assertEqual(bad.json()["ResultCode"], "C2B00012")

    def test_unknown_payer_goes_to_unmatched_then_staff_assigns_and_system_learns(self):
        p, _ = ingest_payment("bank", "B1", "1500", payer_name="J WANJIKU", reference="internet")
        self.assertEqual(p.status, "unmatched")
        from apps.accounts.models import User
        staff = User.objects.create_user(username="fin", password="x" * 12, role="finance")
        self.api.force_authenticate(staff)
        r = self.api.post(f"/api/payments/unmatched/{p.pk}/assign/", {"account_number": self.customer.account_number})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(PayerAlias.objects.filter(kind="bank_name", value="J WANJIKU").exists())
        p2, _ = ingest_payment("bank", "B2", "100", payer_name="j wanjiku", reference="internet")
        self.assertEqual(p2.status, "processed")
        self.assertEqual(p2.match_method, "learned_bank_name")

    def test_family_member_phone_is_learned(self):
        self.c2b(txn="F1", amount="200", phone="254799999999")
        p, _ = ingest_payment("mpesa_c2b", "F2", "200", payer_phone="0799999999", reference="")
        self.assertEqual(p.customer, self.customer)
        self.assertEqual(p.match_method, "learned_phone")

    def test_bank_webhook_requires_valid_signature(self):
        body = json.dumps({"transaction_id": "EQ1", "amount": 1500, "reference": self.customer.account_number}).encode()
        bad = self.api.post("/api/payments/bank/webhook/", body, content_type="application/json", HTTP_X_SIGNATURE="nope")
        self.assertEqual(bad.status_code, 401)
        sig = hmac.new(b"bank-secret", body, hashlib.sha256).hexdigest()
        good = self.api.post("/api/payments/bank/webhook/", body, content_type="application/json", HTTP_X_SIGNATURE=sig)
        self.assertEqual(good.status_code, 200)
        self.assertEqual(Payment.objects.get(provider_txn_id="EQ1").customer, self.customer)

    def test_card_webhook_signature_and_matching(self):
        event = {"event": "charge.success", "data": {"id": 991, "amount": 150000, "reference": "",
                 "customer": {"email": "jane@example.com"}, "metadata": {"account": self.customer.account_number}}}
        body = json.dumps(event).encode()
        sig = hmac.new(b"card-secret", body, hashlib.sha512).hexdigest()
        r = self.api.post("/api/payments/card/webhook/", body, content_type="application/json", HTTP_X_PAYSTACK_SIGNATURE=sig)
        self.assertEqual(r.status_code, 200)
        p = Payment.objects.get(provider="card")
        self.assertEqual(p.amount, Decimal("1500"))
        self.assertEqual(p.customer, self.customer)

    @patch("apps.payments.services.DarajaClient")
    def test_stk_flow_end_to_end(self, daraja):
        daraja.return_value.stk_push.return_value = "ws_CO_123"
        self.api.force_authenticate(self.customer.user)
        r = self.api.post("/api/payments/pay/", {"purpose": "subscription", "plan": self.plan.code}, format="json")
        self.assertEqual(r.status_code, 202, r.content)
        req = PaymentRequest.objects.get(checkout_id="ws_CO_123")
        self.assertEqual(req.amount, Decimal("1500"))
        cb = {"Body": {"stkCallback": {"CheckoutRequestID": "ws_CO_123", "ResultCode": 0, "ResultDesc": "ok",
              "CallbackMetadata": {"Item": [{"Name": "Amount", "Value": 1500}, {"Name": "MpesaReceiptNumber", "Value": "QKX1"},
                                            {"Name": "PhoneNumber", "Value": 254712345678}]}}}}
        anon = APIClient()
        anon.post(f"/api/payments/mpesa/stk/callback/{TOKEN}/", cb, format="json")
        anon.post(f"/api/payments/mpesa/stk/callback/{TOKEN}/", cb, format="json")  # duplicate
        self.assertEqual(Payment.objects.count(), 1)
        req.refresh_from_db()
        self.assertEqual(req.status, "paid")
        self.assertEqual(Subscription.objects.get(customer=self.customer).status, "active")
        status = self.api.get(f"/api/payments/status/{req.reference}/").json()
        self.assertEqual(status["status"], "paid")

    @patch("apps.payments.services.DarajaClient")
    def test_cancelled_stk_activates_nothing(self, daraja):
        daraja.return_value.stk_push.return_value = "ws_CO_9"
        self.api.force_authenticate(self.customer.user)
        self.api.post("/api/payments/pay/", {"purpose": "subscription", "plan": self.plan.code}, format="json")
        cb = {"Body": {"stkCallback": {"CheckoutRequestID": "ws_CO_9", "ResultCode": 1032, "ResultDesc": "Cancelled by user"}}}
        APIClient().post(f"/api/payments/mpesa/stk/callback/{TOKEN}/", cb, format="json")
        self.assertEqual(PaymentRequest.objects.get(checkout_id="ws_CO_9").status, "failed")
        self.assertFalse(Subscription.objects.filter(customer=self.customer, status="active").exists())

    def test_customers_cannot_see_each_others_payment_status(self):
        other = make_customer(phone="0722000000", name="Other Person")
        req = PaymentRequest.objects.create(customer=other, phone=other.phone, purpose="topup", amount=100)
        self.api.force_authenticate(self.customer.user)
        self.assertEqual(self.api.get(f"/api/payments/status/{req.reference}/").status_code, 404)

    def test_bank_statement_upload(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from apps.accounts.models import User
        staff = User.objects.create_user(username="fin2", password="x" * 12, role="finance")
        self.api.force_authenticate(staff)
        csv_text = (f"transaction_id,amount,reference,payer_name\nS1,1500,{self.customer.account_number},JANE W\n"
                    f"S2,300,rent,UNKNOWN PERSON\nS1,1500,{self.customer.account_number},JANE W\n")
        f = SimpleUploadedFile("statement.csv", csv_text.encode(), content_type="text/csv")
        r = self.api.post("/api/payments/bank/statement/", {"file": f}, format="multipart")
        self.assertEqual(r.json(), {"new": 2, "duplicates": 1, "unmatched": 1, "errors": 0})

    def test_customer_cannot_use_staff_tools(self):
        self.api.force_authenticate(self.customer.user)
        self.assertEqual(self.api.get("/api/payments/unmatched/").status_code, 403)


class BankClaimTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        from apps.billing.services import get_or_create_subscription
        cache.clear()
        self.plan = make_plan()
        self.customer = make_customer()
        get_or_create_subscription(self.customer, self.plan)
        self.api = APIClient()
        self.api.force_authenticate(self.customer.user)

    def test_claim_matches_payment_already_received_and_activates(self):
        p, _ = ingest_payment("bank", "FT26331ABC9", "1500", payer_name="JANE W", reference="internet")
        self.assertEqual(p.status, "unmatched")
        r = self.api.post("/api/payments/bank/claim/", {"txn_id": "ft26331abc9", "amount": 1500}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["status"], "verified")
        self.assertEqual(Subscription.objects.get(customer=self.customer).status, "active")

    def test_claim_waits_then_bank_notice_activates_instantly(self):
        r = self.api.post("/api/payments/bank/claim/", {"txn_id": "FT999888777", "amount": 1500}, format="json")
        self.assertEqual(r.json()["status"], "pending")
        ingest_payment("bank", "FT999888777", "1500", payer_name="SOMEONE", reference="no account here")
        self.assertEqual(Subscription.objects.get(customer=self.customer).status, "active")
        self.assertEqual(self.api.get("/api/payments/bank/claim/").json()[0]["status"], "verified")

    def test_wrong_amount_or_someone_elses_payment_rejected(self):
        ingest_payment("bank", "FT111", "2000", reference="nothing")
        r = self.api.post("/api/payments/bank/claim/", {"txn_id": "FT111XXX", "amount": 2000}, format="json")
        self.assertEqual(r.json()["status"], "pending")  # different id: waits
        ingest_payment("bank", "FT222333", "1500", reference="")
        r = self.api.post("/api/payments/bank/claim/", {"txn_id": "FT222333", "amount": 999}, format="json")
        self.assertEqual(r.status_code, 400)
        other = make_customer(phone="0733222111", name="Other Person")
        ingest_payment("bank", "FT444555", "1500", reference=other.account_number)
        r = self.api.post("/api/payments/bank/claim/", {"txn_id": "FT444555", "amount": 1500}, format="json")
        self.assertEqual(r.status_code, 400)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.wallet_balance, 0)

    @patch.dict("os.environ", {"BANK_VERIFY_URL": "https://bank.example/verify"})
    @patch("apps.payments.bank_verify.requests.get")
    def test_bank_api_confirms_instantly(self, get):
        get.return_value.json.return_value = {"found": True, "amount": 1500, "credited_to_us": True, "payer_name": "JANE W"}
        get.return_value.raise_for_status.return_value = None
        r = self.api.post("/api/payments/bank/claim/", {"txn_id": "EQ12345678", "amount": 1500}, format="json")
        self.assertEqual(r.json()["status"], "verified")
        self.assertEqual(Subscription.objects.get(customer=self.customer).status, "active")
