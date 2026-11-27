from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.accounts.models import User
from apps.accounts.permissions import IsCustomer
from apps.audit.middleware import client_ip
from apps.audit.models import audit
from apps.billing.models import Subscription
from apps.billing.services import schedule_downgrade, upgrade_quote
from apps.hotspot.services import CouponError, price_with_coupon, redeem_free_hours, redeem_voucher
from apps.plans.models import Plan

from apps.staff.config import cfg as __cfg

from .models import Customer, normalize_phone

THEMES = [c[0] for c in Customer.Theme.choices]


class RegisterInput(serializers.Serializer):
    full_name = serializers.CharField(max_length=120)
    phone = serializers.CharField(max_length=15)
    email = serializers.EmailField(required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, max_length=128)
    installation_address = serializers.CharField(max_length=255, required=False, allow_blank=True)
    referral_code = serializers.CharField(max_length=12, required=False, allow_blank=True)

    def validate_phone(self, value):
        phone = normalize_phone(value)
        if not phone:
            raise serializers.ValidationError("Enter a valid Kenyan phone number")
        if User.objects.filter(phone=phone).exists():
            raise serializers.ValidationError("This number is already registered")
        return phone

    def validate(self, data):
        validate_password(data["password"], User(username=data["phone"], first_name=data["full_name"]))
        return data


def me_json(c: Customer):
    sub = Subscription.objects.filter(customer=c).select_related("plan", "scheduled_plan").first()
    return {
        "account_number": c.account_number,
        "full_name": c.full_name,
        "phone": c.phone,
        "email": c.email,
        "wallet_balance": c.wallet_balance,
        "auto_renew": c.auto_renew,
        "theme": c.theme,
        "language": c.language,
        "reminder_channels": c.reminder_channels or ["sms"],
        "safe_browsing": c.safe_browsing,
        "marketing_consent": c.marketing_consent,
        "diagnostics_consent": c.diagnostics_consent,
        "site": c.site and c.site.name,
        "referral_code": c.referral_code,
        "subscription": sub and {
            "plan": sub.plan.code,
            "plan_name": sub.plan.name,
            "download_mbps": sub.plan.download_mbps,
            "status": sub.status,
            "expires_at": sub.expires_at,
            "scheduled_plan": sub.scheduled_plan and sub.scheduled_plan.code,
            "pppoe_username": sub.pppoe_username,
            "paused_until": sub.paused_until,
            "price": sub.plan.price,
        },
        "how_to_pay": {"paybill": __cfg().paybill_number, "account": c.account_number},
    }


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([ScopedRateThrottle])
def register(request):
    data = RegisterInput(data=request.data)
    data.is_valid(raise_exception=True)
    d = data.validated_data
    with transaction.atomic():
        user = User.objects.create_user(username=d["phone"], phone=d["phone"], password=d["password"], email=d.get("email", ""))
        referrer = Customer.objects.filter(referral_code=d.get("referral_code") or None).first()
        customer = Customer.objects.create(
            user=user, full_name=d["full_name"], phone=d["phone"], email=d.get("email", ""),
            installation_address=d.get("installation_address", ""), referred_by=referrer,
        )
    audit("customer.registered", customer.account_number, ip=client_ip(request))
    token, _ = Token.objects.get_or_create(user=user)
    return Response({"token": token.key, "me": me_json(customer)}, status=201)


register.cls.throttle_scope = "login"


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([ScopedRateThrottle])
def login(request):
    raw = str(request.data.get("phone") or request.data.get("username") or "").strip()[:150]
    phone = normalize_phone(raw)
    user = authenticate(request, username=phone or raw, password=request.data.get("password", ""))
    if not user:
        audit("auth.failed", phone or "invalid", ip=client_ip(request))
        from django.core.cache import cache as _c

        ip = client_ip(request) or "unknown"
        n = _c.get_or_set(f"failed-login:{ip}", 0, 600)
        _c.set(f"failed-login:{ip}", n + 1, 600)
        if n + 1 == 10:
            from apps.staff.alerts import raise_alert

            raise_alert("brute_force", f"10 failed sign-ins from {ip} in 10 minutes", "critical",
                        "Someone may be guessing passwords. Sign-in is rate-limited; consider blocking this address.",
                        "/admin/audit", f"brute:{ip}")
        return Response({"detail": "Wrong phone number or password"}, status=400)
    audit("auth.login", user.username, actor=user, ip=client_ip(request))
    token, _ = Token.objects.get_or_create(user=user)
    return Response({"token": token.key, "role": user.role, "name": user.first_name or user.username,
                     "portals": portals_for(user)})


login.cls.throttle_scope = "login"


def portals_for(user):
    """Which portals this account can open: admin, technician, agent, customer."""
    out = []
    if user.role in ("owner", "admin", "support", "finance"):
        out.append("admin")
    if user.role in ("owner", "admin", "technician"):
        out.append("technician")
    agent = getattr(user, "agent", None)
    if agent is not None and agent.is_active:
        out.append("agent")
    if hasattr(user, "customer"):
        out.append("customer")
    return out


class MeUpdate(serializers.Serializer):
    full_name = serializers.CharField(max_length=120, required=False)
    email = serializers.EmailField(required=False, allow_blank=True)
    theme = serializers.ChoiceField(choices=THEMES, required=False)
    language = serializers.ChoiceField(choices=["en", "sw"], required=False)
    auto_renew = serializers.BooleanField(required=False)
    reminder_channels = serializers.ListField(child=serializers.ChoiceField(choices=["sms", "push", "whatsapp", "email"]), required=False, max_length=4)
    marketing_consent = serializers.BooleanField(required=False)
    safe_browsing = serializers.BooleanField(required=False)
    diagnostics_consent = serializers.BooleanField(required=False)


@api_view(["GET", "PATCH"])
@permission_classes([IsCustomer])
def me(request):
    c = request.user.customer
    if request.method == "PATCH":
        data = MeUpdate(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        old_email = c.email
        for k, v in data.validated_data.items():
            setattr(c, k, v)
        c.save()
        if "email" in data.validated_data and c.email != old_email:
            request.user.email = c.email
            request.user.save(update_fields=["email"])
            from apps.notifications.services import _sms_backend

            _sms_backend().send(c.phone, "Your Zynet account email was changed. If this wasn't you, contact support right away.")
            audit("customer.email_changed", c.account_number, actor=request.user)
        if "safe_browsing" in data.validated_data:
            sub = Subscription.objects.filter(customer=c, status="active").first()
            if sub:
                from apps.billing.services import sync_radius

                sync_radius(sub)
    return Response(me_json(c))


@api_view(["GET"])
@permission_classes([AllowAny])
def plans(request):
    qs = Plan.objects.filter(is_active=True)
    if request.query_params.get("hotspot") in ("1", "true"):
        qs = qs.filter(is_hotspot=True)
    elif request.query_params.get("hotspot") in ("0", "false"):
        qs = qs.filter(is_hotspot=False)
    from apps.hotspot.services import hotspot_price, in_happy_hour

    happy = in_happy_hour()
    return Response([
        {"price_now": hotspot_price(p) if p.is_hotspot else p.price, "happy_hour": bool(happy and p.is_hotspot),
         "code": p.code, "name": p.name, "download_mbps": p.download_mbps, "upload_mbps": p.upload_mbps,
         "duration": p.duration, "duration_count": p.duration_count, "hours": p.hours, "price": p.price,
         "is_hotspot": p.is_hotspot, "is_business": p.is_business, "data_cap_mb": p.data_cap_mb}
        for p in qs
    ])


def _plan_or_400(code, hotspot=False):
    return Plan.objects.filter(code=code, is_active=True, is_hotspot=hotspot).first()


@api_view(["GET"])
@permission_classes([IsCustomer])
def upgrade_preview(request):
    plan = _plan_or_400(request.query_params.get("plan", ""))
    sub = Subscription.objects.filter(customer=request.user.customer).first()
    if not plan or not sub:
        return Response({"detail": "Unknown plan or no subscription"}, status=400)
    return Response(upgrade_quote(sub, plan))


@api_view(["POST"])
@permission_classes([IsCustomer])
def downgrade(request):
    plan = _plan_or_400(request.data.get("plan", ""))
    sub = Subscription.objects.filter(customer=request.user.customer).first()
    if not plan or not sub or plan.price >= sub.plan.price:
        return Response({"detail": "Choose a lower plan"}, status=400)
    schedule_downgrade(sub, plan)
    return Response({"scheduled_plan": plan.code, "takes_effect": sub.expires_at})


@api_view(["POST"])
@permission_classes([IsCustomer])
def check_coupon(request):
    plan = Plan.objects.filter(code=request.data.get("plan", ""), is_active=True).first()
    if not plan:
        return Response({"detail": "Unknown plan"}, status=400)
    try:
        price, discount, coupon = price_with_coupon(request.data.get("code", ""), plan, customer=request.user.customer)
    except CouponError as exc:
        return Response({"valid": False, "detail": str(exc)}, status=400)
    return Response({"valid": True, "price": price, "discount": discount, "description": coupon.description})


@api_view(["POST"])
@permission_classes([IsCustomer])
@throttle_classes([ScopedRateThrottle])
def redeem_free_time(request):
    try:
        sub = redeem_free_hours(request.user.customer, request.data.get("code", ""))
    except CouponError as exc:
        return Response({"detail": str(exc)}, status=400)
    return Response({"expires_at": sub.expires_at})


redeem_free_time.cls.throttle_scope = "voucher"


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([ScopedRateThrottle])
def voucher_login(request):
    """Captive portal: enter a voucher code to get online. Throttled to stop code guessing."""
    try:
        v = redeem_voucher(request.data.get("code", ""), request.data.get("mac", "")[:17])
    except ValueError as exc:
        audit("voucher.failed", "", {"ip": client_ip(request)})
        return Response({"detail": str(exc)}, status=400)
    return Response({"plan": v.plan.name, "expires_at": v.expires_at, "remaining_mb": v.remaining_mb})


voucher_login.cls.throttle_scope = "voucher"


# ---------- Phone OTP (sign-in without a password, password reset, agent-registered customers) ----------

import hashlib as _hashlib
import secrets as _secrets

from django.core.cache import cache as _cache

OTP_TTL = 600
OTP_MAX_TRIES = 5


def _otp_key(phone):
    return f"otp:{phone}"


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([ScopedRateThrottle])
def otp_request(request):
    phone = normalize_phone(request.data.get("phone", ""))
    # Same answer whether or not the number exists, so nobody can probe who is a customer.
    if phone and User.objects.filter(phone=phone, is_active=True).exists():
        code = f"{_secrets.randbelow(1_000_000):06d}"
        _cache.set(_otp_key(phone), {"h": _hashlib.sha256(code.encode()).hexdigest(), "tries": 0}, OTP_TTL)
        from apps.notifications.services import _sms_backend

        _sms_backend().send(phone, f"Your Zynet code is {code}. It expires in 10 minutes. Never share it.")
    return Response({"detail": "If this number is registered, a code has been sent."})


otp_request.cls.throttle_scope = "login"


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([ScopedRateThrottle])
def otp_verify(request):
    phone = normalize_phone(request.data.get("phone", ""))
    code = str(request.data.get("code", ""))
    entry = _cache.get(_otp_key(phone)) if phone else None
    if not entry or entry["tries"] >= OTP_MAX_TRIES:
        return Response({"detail": "Code expired. Request a new one."}, status=400)
    if not _secrets.compare_digest(entry["h"], _hashlib.sha256(code.encode()).hexdigest()):
        entry["tries"] += 1
        _cache.set(_otp_key(phone), entry, OTP_TTL)
        return Response({"detail": "Wrong code"}, status=400)
    _cache.delete(_otp_key(phone))
    user = User.objects.get(phone=phone)
    new_password = request.data.get("new_password")
    if new_password:
        try:
            validate_password(new_password, user)
        except Exception as exc:
            return Response({"detail": " ".join(getattr(exc, "messages", [str(exc)]))}, status=400)
        user.set_password(new_password)
        user.save(update_fields=["password"])
    audit("auth.otp_login", user.username, actor=user, ip=client_ip(request))
    token, _ = Token.objects.get_or_create(user=user)
    return Response({"token": token.key, "role": user.role})


otp_verify.cls.throttle_scope = "login"
