"""
Password reset and change, with the customer's choice of SMS or email.
- One 6-digit code, valid 10 minutes, 5 tries, stored only as a hash.
- The answer never reveals whether an account, phone or email exists.
- After a change, every other signed-in device is signed out and a confirmation goes out on the same channel.
"""
import hashlib
import secrets

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.mail import send_mail
from django.db.models import Q
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.audit.middleware import client_ip
from apps.audit.models import audit
from apps.customers.models import normalize_phone

from .models import User

TTL, MAX_TRIES = 600, 5
GENERIC = "If that account exists, we've sent a 6-digit code. It expires in 10 minutes."


def find_user(identifier):
    ident = str(identifier or "").strip()[:150]
    if not ident:
        return None
    phone = normalize_phone(ident)
    q = Q(username=ident) | Q(email__iexact=ident) if "@" in ident else Q(username=ident)
    if phone:
        q |= Q(phone=phone) | Q(username=phone)
    return User.objects.filter(q, is_active=True).first()


def email_of(user):
    return user.email or (hasattr(user, "customer") and user.customer.email) or ""


def phone_of(user):
    return user.phone or (hasattr(user, "customer") and user.customer.phone) or ""


def send_on(channel, user, text, subject):
    from apps.notifications.services import _sms_backend

    if channel == "email":
        address = email_of(user)
        if address:
            send_mail(subject, text, settings.DEFAULT_FROM_EMAIL, [address], fail_silently=True)
            return True
        return False
    phone = phone_of(user)
    if phone:
        _sms_backend().send(phone, text)
        return True
    return False


def _key(user):
    return f"pwreset:{user.pk}"


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([ScopedRateThrottle])
def reset_request(request):
    channel = request.data.get("channel")
    if channel not in ("sms", "email"):
        return Response({"detail": "Choose SMS or email"}, status=400)
    user = find_user(request.data.get("identifier"))
    if user:
        code = f"{secrets.randbelow(1_000_000):06d}"
        cache.set(_key(user), {"h": hashlib.sha256(code.encode()).hexdigest(), "tries": 0, "channel": channel}, TTL)
        sent = send_on(channel, user, f"Your Zynet password reset code is {code}. It expires in 10 minutes. "
                                      "Never share it; Zynet staff will never ask for it.", "Your Zynet password reset code")
        audit("auth.reset_requested", user.username, {"channel": channel, "sent": sent}, ip=client_ip(request))
    return Response({"detail": GENERIC})


reset_request.cls.throttle_scope = "login"


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([ScopedRateThrottle])
def reset_confirm(request):
    user = find_user(request.data.get("identifier"))
    entry = cache.get(_key(user)) if user else None
    if not entry or entry["tries"] >= MAX_TRIES:
        return Response({"detail": "This code has expired. Request a new one."}, status=400)
    code = str(request.data.get("code", "")).strip()
    if not secrets.compare_digest(entry["h"], hashlib.sha256(code.encode()).hexdigest()):
        entry["tries"] += 1
        cache.set(_key(user), entry, TTL)
        return Response({"detail": "That code is not right. Check the message and try again."}, status=400)
    new_password = str(request.data.get("new_password", ""))
    try:
        validate_password(new_password, user)
    except Exception as exc:
        return Response({"detail": " ".join(getattr(exc, "messages", [str(exc)]))}, status=400)
    cache.delete(_key(user))
    user.set_password(new_password)
    user.save(update_fields=["password"])
    Token.objects.filter(user=user).delete()  # sign out every other device
    token = Token.objects.create(user=user)
    send_on(entry["channel"], user, "Your Zynet password was just changed. If this wasn't you, contact Zynet support right away.",
            "Your Zynet password was changed")
    audit("auth.password_changed", user.username, {"channel": entry["channel"]}, actor=user, ip=client_ip(request))
    return Response({"token": token.key, "role": user.role, "detail": "Password changed. You're signed in."})


reset_confirm.cls.throttle_scope = "login"
