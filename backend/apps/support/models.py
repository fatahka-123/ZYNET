import uuid

from django.conf import settings
from django.db import models

from apps.customers.models import Customer


def photo_path(instance, filename):
    # Random name: the customer's file name is never used on disk.
    return f"tickets/{instance.ticket_id}/{uuid.uuid4().hex}.jpg"


class Ticket(models.Model):
    class Category(models.TextChoices):
        NO_INTERNET = "no_internet", "No internet"
        SLOW = "slow", "Slow internet"
        EQUIPMENT = "equipment", "Equipment damaged or faulty"
        BILLING = "billing", "Billing or payment"
        HOTSPOT = "hotspot", "Hotspot / voucher"
        OTHER = "other", "Something else"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_PROGRESS = "in_progress", "In progress"
        WAITING = "waiting", "Waiting for customer"
        FIELD_VISIT = "field_visit", "Technician visit booked"
        RESOLVED = "resolved", "Resolved"

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="tickets")
    category = models.CharField(max_length=15, choices=Category.choices)
    description = models.TextField(max_length=2000)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN, db_index=True)
    priority = models.CharField(max_length=8, default="normal")
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    diagnosis = models.JSONField(default=dict, blank=True)  # filled by Network Doctor
    ai_summary = models.TextField(blank=True)  # filled by the AI assistant
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]


class TicketPhoto(models.Model):
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to=photo_path)
    width = models.PositiveIntegerField()
    height = models.PositiveIntegerField()
    uploaded_at = models.DateTimeField(auto_now_add=True)


class TicketMessage(models.Model):
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="messages")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    from_ai = models.BooleanField(default=False)
    body = models.TextField(max_length=4000)
    at = models.DateTimeField(auto_now_add=True)
