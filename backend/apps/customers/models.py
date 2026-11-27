import re
from decimal import Decimal

from django.conf import settings
from django.db import models, transaction


def normalize_phone(raw):
    """Return a Kenyan number as 2547XXXXXXXX / 2541XXXXXXXX, or None if it is not one."""
    if not raw:
        return None
    digits = re.sub(r"\D", "", str(raw))
    if digits.startswith("0") and len(digits) == 10:
        digits = "254" + digits[1:]
    elif len(digits) == 9 and digits[0] in "71":
        digits = "254" + digits
    if re.fullmatch(r"254[17]\d{8}", digits):
        return digits
    return None


class Customer(models.Model):
    class Theme(models.TextChoices):
        AUTO = "auto", "Auto (follow phone)"
        DAYLIGHT = "daylight", "Daylight"
        MIDNIGHT = "midnight", "Midnight"
        SAVANNA = "savanna", "Savanna"
        FOREST = "forest", "Forest"
        OCEAN = "ocean", "Ocean"
        HIGH_CONTRAST = "high_contrast", "High contrast"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="customer")
    tenant = models.CharField(max_length=40, default="default", db_index=True)  # multi-tenant ready
    account_number = models.CharField(max_length=20, unique=True, blank=True)
    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=15, unique=True)
    email = models.EmailField(blank=True)
    installation_address = models.CharField(max_length=255, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    wallet_balance = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    auto_renew = models.BooleanField(default=True)
    theme = models.CharField(max_length=20, choices=Theme.choices, default=Theme.AUTO)
    language = models.CharField(max_length=5, default="en")
    reminder_channels = models.JSONField(default=list, blank=True)  # e.g. ["sms","push","whatsapp"]
    marketing_consent = models.BooleanField(default=False)
    diagnostics_consent = models.BooleanField(default=False)
    site = models.ForeignKey("network.Site", null=True, blank=True, on_delete=models.SET_NULL, related_name="customers")
    safe_browsing = models.BooleanField(default=False)
    preferred_plan = models.ForeignKey("plans.Plan", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    deletion_requested_at = models.DateTimeField(null=True, blank=True)
    referral_code = models.CharField(max_length=12, unique=True, null=True, blank=True)
    referred_by = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        self.phone = normalize_phone(self.phone) or self.phone
        creating = self.pk is None
        super().save(*args, **kwargs)
        if creating and not self.account_number:
            prefix = settings.ISP["ACCOUNT_PREFIX"]
            self.account_number = f"{prefix}{1000 + self.pk}"
            self.referral_code = f"R{1000 + self.pk}"
            super().save(update_fields=["account_number", "referral_code"])

    def __str__(self):
        return f"{self.account_number} {self.full_name}"

    @transaction.atomic
    def adjust_wallet(self, amount, kind, reference=""):
        """The only way money moves in or out of a wallet. Locks the row to stop races."""
        locked = Customer.objects.select_for_update().get(pk=self.pk)
        new_balance = locked.wallet_balance + Decimal(amount)
        if new_balance < 0:
            raise ValueError("Insufficient wallet balance")
        locked.wallet_balance = new_balance
        locked.save(update_fields=["wallet_balance"])
        self.wallet_balance = new_balance
        return WalletEntry.objects.create(
            customer=self, amount=Decimal(amount), kind=kind, reference=reference, balance_after=new_balance
        )


class WalletEntry(models.Model):
    class Kind(models.TextChoices):
        PAYMENT = "payment", "Payment received"
        PLAN = "plan", "Plan purchase"
        UPGRADE = "upgrade", "Upgrade charge"
        CREDIT = "credit", "Credit (outage, reward, coupon)"
        REFUND = "refund", "Refund"
        ADJUSTMENT = "adjustment", "Manual adjustment"
        LOAN = "loan", "Borrow-a-day repayment"
        REFERRAL = "referral", "Referral reward"
        EQUIPMENT = "equipment", "Equipment instalment"

    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="wallet_entries")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    reference = models.CharField(max_length=80, blank=True)
    balance_after = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class PayerAlias(models.Model):
    """
    Other phones or bank account names that have paid for this customer. Learned automatically
    when a payment is matched by account number, so the next payment from them matches on its own.
    """

    class Kind(models.TextChoices):
        PHONE = "phone", "Phone number"
        BANK_NAME = "bank_name", "Bank payer name"

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="payer_aliases")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    value = models.CharField(max_length=120)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["kind", "value"], name="uniq_payer_alias")]
