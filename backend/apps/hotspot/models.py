import hashlib
import hmac
import secrets

from django.conf import settings
from django.db import models

from apps.customers.models import Customer
from apps.plans.models import Plan

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I look-alikes


def new_code(length=10):
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(length))


def hash_code(code):
    """Keyed hash: a leaked database does not reveal usable voucher codes."""
    clean = code.strip().upper().replace("-", "").replace(" ", "")
    return hmac.new(settings.SECRET_KEY.encode(), clean.encode(), hashlib.sha256).hexdigest()


class Voucher(models.Model):
    class Status(models.TextChoices):
        UNUSED = "unused", "Unused"
        ACTIVE = "active", "In use"
        EXPIRED = "expired", "Expired"
        USED_UP = "used_up", "Data used up"
        REVOKED = "revoked", "Revoked"

    code_hash = models.CharField(max_length=64, unique=True)
    code_hint = models.CharField(max_length=4)  # last 4 characters, for support staff
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.UNUSED, db_index=True)
    buyer_phone = models.CharField(max_length=15, blank=True)
    buyer = models.ForeignKey(Customer, null=True, blank=True, on_delete=models.SET_NULL)
    sold_via = models.CharField(max_length=20, default="mpesa")  # mpesa, agent, batch, reward
    # Locked to the first device that uses it: the code can't be shared once it's authorised.
    mac_address = models.CharField(max_length=17, blank=True)
    data_limit_mb = models.PositiveIntegerField(null=True, blank=True)  # None = unlimited
    used_mb = models.PositiveIntegerField(default=0)
    low_notified = models.BooleanField(default=False)
    finished_notified = models.BooleanField(default=False)
    last_usage_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    activated_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"…{self.code_hint} {self.plan.code} {self.status}"

    @property
    def remaining_mb(self):
        return None if self.data_limit_mb is None else max(self.data_limit_mb - self.used_mb, 0)


class Coupon(models.Model):
    class Kind(models.TextChoices):
        PERCENT = "percent", "Percent off"
        FIXED = "fixed", "Fixed KSh off"
        FREE_HOURS = "free_hours", "Free hours of service"

    code = models.CharField(max_length=30, unique=True)
    kind = models.CharField(max_length=12, choices=Kind.choices)
    value = models.DecimalField(max_digits=10, decimal_places=2)
    description = models.CharField(max_length=120, blank=True)
    max_uses = models.PositiveIntegerField(null=True, blank=True)
    used_count = models.PositiveIntegerField(default=0)
    one_per_customer = models.BooleanField(default=True)
    first_payment_only = models.BooleanField(default=False)
    hotspot_allowed = models.BooleanField(default=True)
    subscription_allowed = models.BooleanField(default=True)
    min_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    valid_from = models.DateTimeField(null=True, blank=True)
    valid_until = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.code


class CouponRedemption(models.Model):
    coupon = models.ForeignKey(Coupon, on_delete=models.PROTECT, related_name="redemptions")
    customer = models.ForeignKey(Customer, null=True, blank=True, on_delete=models.SET_NULL)
    phone = models.CharField(max_length=15, blank=True)
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    at = models.DateTimeField(auto_now_add=True)
