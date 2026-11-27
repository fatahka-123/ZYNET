import io
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image
from rest_framework.test import APIClient

from apps.hotspot.models import Coupon, Voucher
from apps.hotspot.services import create_voucher, redeem_voucher
from apps.payments.matching import ingest_payment
from apps.payments.models import PaymentRequest
from apps.support.models import TicketPhoto

from .helpers import make_customer, make_plan

TOKEN = "test-token"


def jpeg_with_gps():
    img = Image.new("RGB", (50, 40), "red")
    exif = Image.Exif()
    exif[0x010F] = "PhoneMaker"  # camera make
    buf = io.BytesIO()
    img.save(buf, "JPEG", exif=exif)
    return buf.getvalue()


@override_settings(MPESA={**__import__("django.conf").conf.settings.MPESA, "CALLBACK_TOKEN": TOKEN, "ALLOWED_IPS": []})
class HotspotTests(TestCase):
    def setUp(self):
        self.hs = make_plan("hs-1d", 50, down=5, duration="day", hotspot=True)

    @patch("apps.payments.services.DarajaClient")
    def test_hotspot_purchase_code_by_sms_then_enter_to_activate(self, daraja):
        daraja.return_value.stk_push.return_value = "ws_HS_1"
        api = APIClient()
        r = api.post("/api/hotspot/buy/", {"phone": "0711000111", "plan": "hs-1d", "mac": "AA:BB:CC:DD:EE:FF"}, format="json")
        self.assertEqual(r.status_code, 202, r.content)
        ref = r.json()["reference"]
        cb = {"Body": {"stkCallback": {"CheckoutRequestID": "ws_HS_1", "ResultCode": 0, "ResultDesc": "ok",
              "CallbackMetadata": {"Item": [{"Name": "Amount", "Value": 50}, {"Name": "MpesaReceiptNumber", "Value": "HS1"},
                                            {"Name": "PhoneNumber", "Value": 254711000111}]}}}}
        with patch("apps.notifications.backends.ConsoleBackend.send") as send:
            api.post(f"/api/payments/mpesa/stk/callback/{TOKEN}/", cb, format="json")
            to, text = send.call_args[0]
        self.assertEqual(to, "254711000111")
        code = text.split("code: ")[1].split(".")[0]
        status = api.get(f"/api/hotspot/status/{ref}/").json()
        self.assertEqual(status["status"], "paid")
        self.assertNotIn("code", status)  # the code only travels by SMS
        v = Voucher.objects.get()
        self.assertEqual(v.status, "unused")
        r = api.post("/api/hotspot/login/", {"code": code, "mac": "AA:BB:CC:DD:EE:FF"}, format="json")
        self.assertEqual(r.status_code, 200)
        v.refresh_from_db()
        self.assertEqual(v.status, "active")
        r = api.post("/api/hotspot/login/", {"code": code, "mac": "11:11:11:11:11:11"}, format="json")
        self.assertEqual(r.status_code, 400)  # can't be reshared to another device

    def test_paybill_hotspot_account_creates_voucher(self):
        p, _ = ingest_payment("mpesa_c2b", "HSP1", "60", payer_phone="0711000222", reference="hotspot")
        self.assertEqual(p.status, "processed")
        self.assertEqual(Voucher.objects.get().plan, self.hs)

    def test_voucher_codes_hashed_and_expire(self):
        v, code = create_voucher(self.hs)
        self.assertNotIn(code, v.code_hash)
        redeem_voucher(code)
        v.refresh_from_db()
        with self.assertRaises(ValueError):
            redeem_voucher(code, now=v.expires_at + timedelta(seconds=1))
        with self.assertRaises(ValueError):
            redeem_voucher("WRONGCODE1")

    def test_voucher_guessing_is_throttled(self):
        api = APIClient()
        codes = [api.post("/api/hotspot/login/", {"code": f"BAD{i:07d}"}, format="json").status_code for i in range(12)]
        self.assertIn(429, codes)

    def test_percent_coupon_on_hotspot(self):
        from apps.hotspot.services import price_with_coupon
        Coupon.objects.create(code="karibu20", kind="percent", value=20)
        price, discount, _ = price_with_coupon("KARIBU20", self.hs, phone="254711000111")
        self.assertEqual((price, discount), (Decimal("40"), Decimal("10")))


@override_settings(MPESA={**__import__("django.conf").conf.settings.MPESA, "CALLBACK_TOKEN": TOKEN, "ALLOWED_IPS": []})
class CustomerApiTests(TestCase):
    def setUp(self):
        self.plan = make_plan()
        self.api = APIClient()

    def test_register_login_and_change_theme(self):
        r = self.api.post("/api/auth/register/", {"full_name": "Brian Otieno", "phone": "0733111222",
                                                   "password": "Safari-Net-2026"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertTrue(r.json()["me"]["account_number"].startswith("ZN"))
        login = self.api.post("/api/auth/login/", {"phone": "254733111222", "password": "Safari-Net-2026"}, format="json")
        self.api.credentials(HTTP_AUTHORIZATION="Token " + login.json()["token"])
        r = self.api.patch("/api/me/", {"theme": "midnight", "language": "sw"}, format="json")
        self.assertEqual(r.json()["theme"], "midnight")
        self.assertEqual(self.api.patch("/api/me/", {"theme": "neon-pink"}, format="json").status_code, 400)

    def test_weak_password_rejected(self):
        r = self.api.post("/api/auth/register/", {"full_name": "A B", "phone": "0733111223", "password": "12345678"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_free_hours_coupon_extends_service(self):
        from apps.billing.services import purchase_period
        c = make_customer(wallet=1500)
        sub = purchase_period(c, self.plan)
        before = sub.expires_at
        Coupon.objects.create(code="STORM1DAY", kind="free_hours", value=24)
        self.api.force_authenticate(c.user)
        r = self.api.post("/api/coupons/free-time/", {"code": "storm1day"}, format="json")
        self.assertEqual(r.status_code, 200)
        sub.refresh_from_db()
        self.assertEqual(sub.expires_at, before + timedelta(hours=24))
        self.assertEqual(self.api.post("/api/coupons/free-time/", {"code": "storm1day"}, format="json").status_code, 400)

    def test_security_headers_present(self):
        r = self.api.get("/api/plans/")
        self.assertIn("default-src 'self'", r["Content-Security-Policy"])
        self.assertEqual(r["X-Frame-Options"], "DENY")


@override_settings(MEDIA_ROOT="/tmp/isp_test_media")
class PhotoComplaintTests(TestCase):
    def setUp(self):
        self.customer = make_customer()
        self.api = APIClient()
        self.api.force_authenticate(self.customer.user)

    def test_ticket_with_photo_strips_metadata(self):
        f = SimpleUploadedFile("router.jpg", jpeg_with_gps(), content_type="image/jpeg")
        r = self.api.post("/api/support/tickets/", {"category": "equipment", "description": "Red light on router",
                                                     "photos": [f]}, format="multipart")
        self.assertEqual(r.status_code, 201, r.content)
        photo = TicketPhoto.objects.get()
        saved = Image.open(photo.image.path)
        self.assertEqual(len(saved.getexif()), 0)
        self.assertNotIn("router", photo.image.name)
        self.assertEqual(self.api.get(r.json()["photos"][0]).status_code, 200)

    def test_fake_image_rejected(self):
        f = SimpleUploadedFile("evil.jpg", b"<?php system($_GET['x']); ?>", content_type="image/jpeg")
        r = self.api.post("/api/support/tickets/", {"category": "other", "description": "x", "photos": [f]}, format="multipart")
        self.assertEqual(r.status_code, 400)

    def test_other_customers_cannot_open_photos(self):
        f = SimpleUploadedFile("a.jpg", jpeg_with_gps(), content_type="image/jpeg")
        url = self.api.post("/api/support/tickets/", {"category": "slow", "description": "slow", "photos": [f]},
                            format="multipart").json()["photos"][0]
        stranger = make_customer(phone="0744000000", name="Stranger")
        other = APIClient()
        other.force_authenticate(stranger.user)
        self.assertEqual(other.get(url).status_code, 404)

    def test_too_many_photos_rejected(self):
        files = [SimpleUploadedFile(f"{i}.jpg", jpeg_with_gps(), content_type="image/jpeg") for i in range(6)]
        r = self.api.post("/api/support/tickets/", {"category": "slow", "description": "x", "photos": files}, format="multipart")
        self.assertEqual(r.status_code, 400)
