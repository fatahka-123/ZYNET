import csv
import io
import json
import logging

from django.conf import settings
from django.db import transaction
from django.views.decorators.csrf import csrf_exempt
from rest_framework import serializers, status
from rest_framework.decorators import api_view, authentication_classes, parser_classes, permission_classes, throttle_classes
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.accounts.permissions import HasRole, IsCustomer
from apps.customers.models import Customer, normalize_phone
from apps.hotspot.services import CouponError
from apps.plans.models import Plan

from . import services
from .matching import find_account_number, ingest_payment, is_hotspot_reference, process_payment
from .models import Payment, PaymentRequest, RawCallback
from .providers.mpesa import parse_c2b, parse_stk_callback
from .security import mpesa_request_allowed, valid_hmac

log = logging.getLogger(__name__)
ACCEPT = {"ResultCode": 0, "ResultDesc": "Accepted"}


def _store_raw(request, provider):
    headers = {k: v for k, v in request.headers.items() if k.lower() not in ("authorization", "cookie")}
    return RawCallback.objects.create(
        provider=provider, path=request.path[:200], ip=request.META.get("REMOTE_ADDR"),
        headers=headers, body=request.body.decode("utf-8", "replace")[:20000],
    )


# ---------- Customer-initiated payments ----------

class PayInput(serializers.Serializer):
    purpose = serializers.ChoiceField(choices=["subscription", "upgrade", "topup"])
    plan = serializers.SlugRelatedField(slug_field="code", queryset=Plan.objects.filter(is_active=True, is_hotspot=False), required=False)
    coupon = serializers.CharField(required=False, allow_blank=True, max_length=30)
    phone = serializers.CharField(required=False, max_length=15)
    amount = serializers.DecimalField(required=False, max_digits=10, decimal_places=0, min_value=10, max_value=150000)

    def validate(self, data):
        if data["purpose"] in ("subscription", "upgrade") and not data.get("plan"):
            raise serializers.ValidationError("plan is required")
        if data["purpose"] == "topup" and not data.get("amount"):
            raise serializers.ValidationError("amount is required")
        if data.get("phone") and not normalize_phone(data["phone"]):
            raise serializers.ValidationError("Enter a valid Kenyan phone number")
        return data


@api_view(["POST"])
@permission_classes([IsCustomer])
@throttle_classes([ScopedRateThrottle])
def pay(request):
    data = PayInput(data=request.data)
    data.is_valid(raise_exception=True)
    d = data.validated_data
    try:
        outcome, req = services.start_customer_payment(
            request.user.customer, d["purpose"], plan=d.get("plan"), coupon_code=d.get("coupon", ""),
            phone=normalize_phone(d.get("phone")) if d.get("phone") else None, topup_amount=d.get("amount"),
        )
    except (ValueError, CouponError) as exc:
        return Response({"detail": str(exc)}, status=400)
    body = {"outcome": outcome}
    if req:
        body.update({"reference": str(req.reference), "amount": req.amount})
    if outcome == "failed":
        return Response({**body, "detail": services.failure_message(req)}, status=503 if req.result.get("error") == "not_configured" else 502)
    return Response(body, status=202 if outcome == "pending" else 200)


pay.cls.throttle_scope = "payment"


@api_view(["GET"])
@permission_classes([IsCustomer])
def payment_status(request, reference):
    req = PaymentRequest.objects.filter(reference=reference, customer=request.user.customer).first()
    if not req:
        return Response(status=404)
    return Response({"status": req.status, "amount": req.amount, "purpose": req.purpose})


class HotspotInput(serializers.Serializer):
    phone = serializers.CharField(max_length=15)
    plan = serializers.SlugRelatedField(slug_field="code", queryset=Plan.objects.filter(is_active=True, is_hotspot=True))
    mac = serializers.RegexField(r"^([0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}$", required=False, allow_blank=True)
    coupon = serializers.CharField(required=False, allow_blank=True, max_length=30)
    send_to = serializers.CharField(required=False, allow_blank=True, max_length=15)
    auto_topup = serializers.BooleanField(required=False, default=False)


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([ScopedRateThrottle])
def hotspot_buy(request):
    data = HotspotInput(data=request.data)
    data.is_valid(raise_exception=True)
    d = data.validated_data
    phone = normalize_phone(d["phone"])
    if not phone:
        return Response({"detail": "Enter a valid M-Pesa number"}, status=400)
    recipient = ""
    if d.get("send_to"):
        recipient = normalize_phone(d["send_to"])
        if not recipient:
            return Response({"detail": "Enter a valid phone number to send the gift to"}, status=400)
    try:
        req = services.start_hotspot_purchase(phone, d["plan"], d.get("mac", ""), d.get("coupon", ""), recipient,
                                              auto_topup=d.get("auto_topup", False))
    except (ValueError, CouponError) as exc:
        return Response({"detail": str(exc)}, status=400)
    if req.status == PaymentRequest.Status.FAILED:
        return Response({"detail": services.failure_message(req, settings.ISP["HOTSPOT_ACCOUNT"])},
                        status=503 if req.result.get("error") == "not_configured" else 502)
    return Response({"reference": str(req.reference), "amount": req.amount}, status=202)


hotspot_buy.cls.throttle_scope = "payment"


@api_view(["GET"])
@permission_classes([AllowAny])
@throttle_classes([ScopedRateThrottle])
def hotspot_status(request, reference):
    """The Wi-Fi page polls this. The code itself is only ever sent by SMS to the number that paid."""
    req = PaymentRequest.objects.filter(reference=reference, purpose=PaymentRequest.Purpose.HOTSPOT).first()
    if not req:
        return Response(status=404)
    to = req.recipient_phone or req.phone
    return Response({"status": req.status, "sent_to": to[:5] + "****" + to[-3:] if to else "", "gift": bool(req.recipient_phone)})


hotspot_status.cls.throttle_scope = "voucher"


# ---------- Provider notifications (server to server) ----------

@csrf_exempt
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([])
def mpesa_stk_callback(request, token):
    raw = _store_raw(request, "mpesa_stk")
    if not mpesa_request_allowed(request, token):
        raw.error = "rejected: token/ip"
        raw.save(update_fields=["error"])
        return Response(status=403)
    try:
        cb = parse_stk_callback(json.loads(request.body))
    except (ValueError, KeyError) as exc:
        raw.error = f"bad payload: {exc}"
        raw.save(update_fields=["error"])
        return Response(ACCEPT)
    req = PaymentRequest.objects.filter(checkout_id=cb["checkout_id"]).first()
    if req is None:
        raw.error = "unknown checkout id"
        raw.save(update_fields=["error"])
        return Response(ACCEPT)
    if cb["result_code"] != 0:
        PaymentRequest.objects.filter(pk=req.pk, status=PaymentRequest.Status.PENDING).update(
            status=PaymentRequest.Status.FAILED, result={"reason": cb["result_desc"][:200]}
        )
    else:
        ingest_payment(
            "mpesa_stk", cb["receipt"], cb["amount"], payer_phone=cb["phone"],
            reference=req.customer.account_number if req.customer else "HOTSPOT", raw=cb, request=req,
        )
    raw.accepted = True
    raw.save(update_fields=["accepted"])
    return Response(ACCEPT)


@csrf_exempt
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([])
def mpesa_c2b_validation(request, token):
    """Safaricom asks before taking the customer's money: reject unknown account numbers."""
    if not mpesa_request_allowed(request, token):
        return Response(status=403)
    try:
        body = json.loads(request.body)
    except ValueError:
        return Response({"ResultCode": "C2B00012", "ResultDesc": "Rejected"})
    ref = body.get("BillRefNumber", "")
    acct = find_account_number(ref)
    if is_hotspot_reference(ref) or (acct and Customer.objects.filter(account_number__iexact=acct).exists()):
        return Response({"ResultCode": "0", "ResultDesc": "Accepted"})
    return Response({"ResultCode": "C2B00012", "ResultDesc": "Invalid Account Number"})


@csrf_exempt
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([])
def mpesa_c2b_confirmation(request, token):
    raw = _store_raw(request, "mpesa_c2b")
    if not mpesa_request_allowed(request, token):
        raw.error = "rejected: token/ip"
        raw.save(update_fields=["error"])
        return Response(status=403)
    try:
        c = parse_c2b(json.loads(request.body))
        ingest_payment("mpesa_c2b", c["txn_id"], c["amount"], c["phone"], c["name"], c["reference"], raw=c)
    except (ValueError, KeyError) as exc:
        raw.error = f"bad payload: {exc}"
        raw.save(update_fields=["error"])
        return Response(ACCEPT)
    raw.accepted = True
    raw.save(update_fields=["accepted"])
    return Response(ACCEPT)


@csrf_exempt
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([])
def bank_webhook(request):
    """
    Generic bank collection notification. Body: {transaction_id, amount, reference, payer_name, payer_phone}.
    Header X-Signature = hex HMAC-SHA256 of the raw body with BANK_WEBHOOK_SECRET.
    Each bank's own format gets a small adapter that maps to these fields.
    """
    from django.conf import settings

    raw = _store_raw(request, "bank")
    if not valid_hmac(settings.BANK_WEBHOOK_SECRET, request.body, request.headers.get("X-Signature", "")):
        raw.error = "bad signature"
        raw.save(update_fields=["error"])
        return Response(status=401)
    try:
        b = json.loads(request.body)
        payment, created = ingest_payment(
            "bank", str(b["transaction_id"]), b["amount"], b.get("payer_phone", ""),
            b.get("payer_name", ""), b.get("reference", ""), raw=b,
        )
    except (ValueError, KeyError) as exc:
        raw.error = f"bad payload: {exc}"
        raw.save(update_fields=["error"])
        return Response({"detail": "bad payload"}, status=400)
    raw.accepted = True
    raw.save(update_fields=["accepted"])
    return Response({"status": payment.status, "duplicate": not created})


@csrf_exempt
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([])
def card_webhook(request):
    """Paystack-style gateway: header x-paystack-signature = HMAC-SHA512 of body with the secret key."""
    import hashlib

    from django.conf import settings

    raw = _store_raw(request, "card")
    if not valid_hmac(settings.CARD_WEBHOOK_SECRET, request.body, request.headers.get("X-Paystack-Signature", ""), hashlib.sha512):
        raw.error = "bad signature"
        raw.save(update_fields=["error"])
        return Response(status=401)
    try:
        event = json.loads(request.body)
        if event.get("event") != "charge.success":
            return Response({"ignored": True})
        data = event["data"]
        req = PaymentRequest.objects.filter(reference=data.get("reference")).first() if data.get("reference") else None
        ingest_payment(
            "card", str(data["id"]), int(data["amount"]) / 100, (data.get("customer") or {}).get("phone", ""),
            (data.get("customer") or {}).get("email", ""), data.get("metadata", {}).get("account", "") if isinstance(data.get("metadata"), dict) else "",
            raw=data, request=req,
        )
    except (ValueError, KeyError) as exc:
        raw.error = f"bad payload: {exc}"
        raw.save(update_fields=["error"])
        return Response({"detail": "bad payload"}, status=400)
    raw.accepted = True
    raw.save(update_fields=["accepted"])
    return Response({"ok": True})


# ---------- Staff tools ----------

@api_view(["POST"])
@permission_classes([HasRole.of("finance", "admin")])
@parser_classes([MultiPartParser])
def bank_statement_upload(request):
    """
    For banks without an API: upload the day's CSV statement.
    Columns: transaction_id, amount, reference, payer_name (payer_phone optional). Credits only.
    """
    f = request.FILES.get("file")
    if not f or f.size > 5 * 1024 * 1024:
        return Response({"detail": "Upload a CSV under 5 MB"}, status=400)
    reader = csv.DictReader(io.StringIO(f.read().decode("utf-8-sig")))
    summary = {"new": 0, "duplicates": 0, "unmatched": 0, "errors": 0}
    for row in reader:
        try:
            p, created = ingest_payment(
                "bank", row["transaction_id"].strip(), row["amount"].replace(",", ""),
                row.get("payer_phone", ""), row.get("payer_name", ""), row.get("reference", ""), raw=row,
            )
        except (ValueError, KeyError, ArithmeticError):
            summary["errors"] += 1
            continue
        summary["new" if created else "duplicates"] += 1
        summary["unmatched"] += p.status == Payment.Status.UNMATCHED
    return Response(summary)


@api_view(["GET"])
@permission_classes([HasRole.of("finance", "admin", "support")])
def unmatched_list(request):
    rows = Payment.objects.filter(status=Payment.Status.UNMATCHED)[:200]
    return Response([
        {"id": p.pk, "provider": p.provider, "txn": p.provider_txn_id, "amount": p.amount,
         "phone": p.payer_phone, "name": p.payer_name, "reference": p.reference, "received_at": p.received_at}
        for p in rows
    ])


@api_view(["POST"])
@permission_classes([HasRole.of("finance", "admin")])
def unmatched_assign(request, payment_id):
    customer = Customer.objects.filter(account_number__iexact=request.data.get("account_number", "")).first()
    if not customer:
        return Response({"detail": "Unknown account number"}, status=400)
    payment = Payment.objects.filter(pk=payment_id, status=Payment.Status.UNMATCHED).first()
    if not payment:
        return Response(status=404)
    process_payment(payment.pk, assigned_customer=customer, actor=request.user)
    return Response({"status": "processed", "customer": customer.account_number})


@api_view(["GET", "POST"])
@permission_classes([IsCustomer])
@throttle_classes([ScopedRateThrottle])
def bank_claim(request):
    """Home customers who paid by bank enter the transaction ID for instant verification."""
    from .matching import claim_bank_payment
    from .models import PaymentClaim

    c = request.user.customer
    if request.method == "GET":
        return Response([{"txn_id": x.txn_id, "amount": x.amount, "status": x.status, "note": x.note, "at": x.created_at}
                         for x in PaymentClaim.objects.filter(customer=c)[:10]])
    try:
        claim, message = claim_bank_payment(c, request.data.get("txn_id"), request.data.get("amount"))
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=400)
    return Response({"status": claim.status if claim else "verified", "message": message})


bank_claim.cls.throttle_scope = "payment"
