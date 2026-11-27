from django.db import models

from apps.customers.models import Customer


class Notification(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=40, db_index=True)
    channel = models.CharField(max_length=12, default="sms")
    # Same key twice = same message; the unique constraint stops duplicate reminders.
    dedupe_key = models.CharField(max_length=120, null=True, blank=True)
    body = models.TextField()
    status = models.CharField(max_length=12, default="queued")  # queued, sent, failed
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["customer", "kind", "channel", "dedupe_key"], name="uniq_notification_once")
        ]


class PushSubscription(models.Model):
    """A browser/phone that agreed to receive Zynet push notifications (Web Push, VAPID)."""

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="push_subscriptions")
    endpoint = models.URLField(max_length=500, unique=True)
    p256dh = models.CharField(max_length=200)
    auth = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
