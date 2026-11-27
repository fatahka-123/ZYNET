import secrets

from django.db import models

from apps.customers.models import Customer
from apps.plans.models import Plan


def _pppoe_password():
    alphabet = "ABCDEFGHJKMNPQRSTUVWXYZabcdefghjkmnpqrstuvwxyz23456789"
    return "".join(secrets.choice(alphabet) for _ in range(12))


class Subscription(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Awaiting first payment"
        ACTIVE = "active", "Active"
        GRACE = "grace", "Expired, in grace period"
        EXPIRED = "expired", "Expired"
        SUSPENDED = "suspended", "Suspended by staff"
        PAUSED = "paused", "Paused by customer"

    customer = models.OneToOneField(Customer, on_delete=models.CASCADE, related_name="subscription")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="subscriptions")
    scheduled_plan = models.ForeignKey(Plan, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True)
    started_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    pppoe_username = models.CharField(max_length=40, unique=True)
    # RADIUS needs the clear password for PPPoE CHAP; protect this database and its backups accordingly.
    pppoe_password = models.CharField(max_length=40, default=_pppoe_password)
    paused_until = models.DateTimeField(null=True, blank=True)
    paused_remaining_seconds = models.PositiveIntegerField(default=0)
    pause_days_used = models.PositiveIntegerField(default=0)
    pause_year = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.customer.account_number} {self.plan.code} {self.status}"

    @property
    def is_online_allowed(self):
        return self.status in (self.Status.ACTIVE, self.Status.GRACE)


class Loan(models.Model):
    """Borrow-a-day: service now, repaid automatically from the next payment."""

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        REPAID = "repaid", "Repaid"

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="loans")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    hours = models.PositiveIntegerField(default=24)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.OPEN, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    repaid_at = models.DateTimeField(null=True, blank=True)


class PauseRequest(models.Model):
    """Customers ask to pause while travelling; an admin approves or declines."""

    class Status(models.TextChoices):
        PENDING = "pending", "Waiting for approval"
        APPROVED = "approved", "Approved (starts on the chosen date)"
        ACTIVE = "active", "Pause in progress"
        REJECTED = "rejected", "Declined"
        CANCELLED = "cancelled", "Cancelled by customer"

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="pause_requests")
    days = models.PositiveIntegerField()
    start_date = models.DateField()
    reason = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    decided_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    decided_at = models.DateTimeField(null=True, blank=True)
    staff_note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class EquipmentPlan(models.Model):
    """Router or outdoor unit paid off in monthly instalments, collected automatically from the wallet."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Paying"
        PAID = "paid", "Fully paid"
        CANCELLED = "cancelled", "Cancelled"

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="equipment_plans")
    item = models.CharField(max_length=80)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    deposit = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    months = models.PositiveIntegerField()
    paid = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    next_due = models.DateField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    reminded_for = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def monthly(self):
        from decimal import ROUND_UP, Decimal

        return ((self.total - self.deposit) / self.months).quantize(Decimal("1"), rounding=ROUND_UP)

    @property
    def balance(self):
        return max(self.total - self.paid, 0)
