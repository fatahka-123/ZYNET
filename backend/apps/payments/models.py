import uuid

from django.db import models

from apps.customers.models import Customer
from apps.hotspot.models import Coupon
from apps.plans.models import Plan


class PaymentRequest(models.Model):
    """A payment we asked for (STK Push, card checkout). Ties the money to its purpose."""

    class Purpose(models.TextChoices):
        SUBSCRIPTION = "subscription", "Buy or renew a plan"
        UPGRADE = "upgrade", "Upgrade plan"
        TOPUP = "topup", "Wallet top-up"
        HOTSPOT = "hotspot", "Hotspot voucher"
        AGENT_FLOAT = "agent_float", "Agent float top-up"
        EQUIPMENT = "equipment", "Equipment instalment"

    class Status(models.TextChoices):
        PENDING = "pending", "Waiting for customer"
        PAID = "paid", "Paid"
        FAILED = "failed", "Failed or cancelled"

    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    customer = models.ForeignKey(Customer, null=True, blank=True, on_delete=models.SET_NULL)
    phone = models.CharField(max_length=15)
    purpose = models.CharField(max_length=15, choices=Purpose.choices)
    plan = models.ForeignKey(Plan, null=True, blank=True, on_delete=models.PROTECT)
    coupon = models.ForeignKey(Coupon, null=True, blank=True, on_delete=models.SET_NULL)
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    provider = models.CharField(max_length=20, default="mpesa_stk")
    checkout_id = models.CharField(max_length=80, unique=True, null=True, blank=True)
    mac_address = models.CharField(max_length=17, blank=True)
    recipient_phone = models.CharField(max_length=15, blank=True)  # gift Wi-Fi: code goes to this number
    auto_topup = models.BooleanField(default=False)
    renews_voucher = models.ForeignKey("hotspot.Voucher", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    agent = models.ForeignKey("agents.Agent", null=True, blank=True, on_delete=models.SET_NULL, related_name="float_requests")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    result = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class Payment(models.Model):
    """Money that actually arrived, from any channel. One row per provider transaction, ever."""

    class Provider(models.TextChoices):
        MPESA_STK = "mpesa_stk", "M-Pesa STK Push"
        MPESA_C2B = "mpesa_c2b", "M-Pesa Paybill"
        BANK = "bank", "Bank transfer"
        CARD = "card", "Card / gateway"
        AGENT = "agent", "Agent cash"

    class Status(models.TextChoices):
        RECEIVED = "received", "Received"
        UNMATCHED = "unmatched", "Unmatched - needs staff"
        PROCESSED = "processed", "Processed"
        REJECTED = "rejected", "Rejected"

    provider = models.CharField(max_length=12, choices=Provider.choices)
    provider_txn_id = models.CharField(max_length=80)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    payer_phone = models.CharField(max_length=15, blank=True)
    payer_name = models.CharField(max_length=120, blank=True)
    reference = models.CharField(max_length=120, blank=True)
    customer = models.ForeignKey(Customer, null=True, blank=True, on_delete=models.SET_NULL, related_name="payments")
    request = models.ForeignKey(PaymentRequest, null=True, blank=True, on_delete=models.SET_NULL)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.RECEIVED, db_index=True)
    match_method = models.CharField(max_length=20, blank=True)
    note = models.CharField(max_length=255, blank=True)
    raw = models.JSONField(default=dict, blank=True)
    received_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-received_at"]
        constraints = [
            models.UniqueConstraint(fields=["provider", "provider_txn_id"], name="uniq_provider_txn")
        ]

    def __str__(self):
        return f"{self.provider}:{self.provider_txn_id} KSh {self.amount}"


class RawCallback(models.Model):
    """Every notification exactly as received, stored before processing, for audit and replay."""

    provider = models.CharField(max_length=20)
    path = models.CharField(max_length=200)
    ip = models.GenericIPAddressField(null=True, blank=True)
    headers = models.JSONField(default=dict)
    body = models.TextField()
    accepted = models.BooleanField(default=False)
    error = models.TextField(blank=True)
    received_at = models.DateTimeField(auto_now_add=True)


class PaymentClaim(models.Model):
    """
    "I paid by bank: here's my transaction ID." Verified at once against payments we've already
    received or the bank's API; otherwise matched automatically the moment the bank's notice arrives.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Waiting for the bank"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Not accepted"

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="payment_claims")
    provider = models.CharField(max_length=12, default="bank")
    txn_id = models.CharField(max_length=80, db_index=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    note = models.CharField(max_length=255, blank=True)
    payment = models.ForeignKey(Payment, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
