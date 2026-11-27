from decimal import Decimal

from django.db import models


class BusinessSettings(models.Model):
    """One row of settings the owner can change in the admin dashboard, without touching code."""

    brand_name = models.CharField(max_length=60, default="Zynet")
    tagline = models.CharField(max_length=80, default="Beyond Connection")
    support_phone = models.CharField(max_length=20, blank=True)
    support_email = models.EmailField(blank=True)
    support_whatsapp = models.CharField(max_length=20, blank=True)
    paybill_number = models.CharField(max_length=12, blank=True)  # blank = the Daraja shortcode
    grace_hours = models.PositiveIntegerField(default=6)
    reminder_days_before = models.PositiveIntegerField(default=2)
    quiet_hours_start = models.PositiveIntegerField(default=21)
    quiet_hours_end = models.PositiveIntegerField(default=7)
    referral_reward = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("200"))
    welcome_reward = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("100"))
    max_pause_days = models.PositiveIntegerField(default=14)
    outage_credit_minutes = models.PositiveIntegerField(default=60)
    low_data_percent = models.PositiveIntegerField(default=80)
    hotspot_message = models.CharField(max_length=160, default="Data from KSh 10. Pay with M-Pesa, get your code by SMS.")
    # Hotspot innovations
    loyalty_every = models.PositiveIntegerField(default=10)  # every Nth hotspot purchase is followed by a free one; 0 = off
    happy_hour_start = models.PositiveIntegerField(default=23)
    happy_hour_end = models.PositiveIntegerField(default=5)
    happy_hour_discount = models.PositiveIntegerField(default=0)  # percent off hotspot packages in that window; 0 = off
    # Who gets alert messages
    alert_phones = models.CharField(max_length=200, blank=True)  # comma-separated; blank = every admin's phone
    alert_emails = models.CharField(max_length=300, blank=True)
    alert_min_severity = models.CharField(max_length=10, default="critical")  # warning or critical
    # Customer router monitoring
    offline_alert_minutes = models.PositiveIntegerField(default=30)  # tell the customer + alert staff after this long
    offline_job_minutes = models.PositiveIntegerField(default=120)   # open a repair job after this long (0 = never)
    weak_signal_dbm = models.IntegerField(default=-75)               # outdoor unit signal at or below this = weak
    unstable_reconnects = models.PositiveIntegerField(default=4)     # this many new sessions in an hour = unstable
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "business settings"
        verbose_name_plural = "business settings"

    def save(self, *args, **kwargs):
        self.pk = 1  # always a single row
        super().save(*args, **kwargs)


class Alert(models.Model):
    """Something that needs a person's attention. Raised automatically; admins acknowledge and resolve."""

    class Severity(models.TextChoices):
        INFO = "info", "Info"
        WARNING = "warning", "Warning"
        CRITICAL = "critical", "Critical"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        ACKNOWLEDGED = "acknowledged", "Acknowledged"
        RESOLVED = "resolved", "Resolved"

    kind = models.CharField(max_length=40, db_index=True)
    severity = models.CharField(max_length=10, choices=Severity.choices, default=Severity.WARNING)
    title = models.CharField(max_length=160)
    detail = models.TextField(blank=True)
    link = models.CharField(max_length=120, blank=True)  # where in the admin to look
    dedupe_key = models.CharField(max_length=120, blank=True, db_index=True)
    status = models.CharField(max_length=13, choices=Status.choices, default=Status.OPEN, db_index=True)
    count = models.PositiveIntegerField(default=1)  # repeats while still open
    acknowledged_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-last_seen_at"]
