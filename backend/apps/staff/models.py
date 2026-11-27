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
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "business settings"
        verbose_name_plural = "business settings"

    def save(self, *args, **kwargs):
        self.pk = 1  # always a single row
        super().save(*args, **kwargs)
