import logging
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.module_loading import import_string

from .models import Notification


def _cfg():
    from apps.staff.config import cfg

    return cfg()

log = logging.getLogger(__name__)


def _sms_backend():
    return import_string(settings.SMS_BACKEND)()


def notify(customer, kind, body, dedupe_key=None, channels=None):
    """
    Send a message on the customer's channels. With a dedupe_key, the same message is never
    sent twice (safe if a scheduled job runs again after a restart).
    Push, WhatsApp and email plug in here alongside SMS.
    """
    channels = channels or customer.reminder_channels or ["sms"]
    sent = []
    for channel in channels:
        try:
            with transaction.atomic():
                n = Notification.objects.create(
                    customer=customer, kind=kind, channel=channel, dedupe_key=dedupe_key, body=body
                )
        except IntegrityError:
            continue  # already sent for this key
        try:
            if channel == "sms":
                _sms_backend().send(customer.phone, body)
            elif channel == "whatsapp":
                from .backends import send_whatsapp

                send_whatsapp(customer.phone, body)
            elif channel == "push":
                from .backends import send_push

                for sub in customer.push_subscriptions.all():
                    send_push(sub, _cfg().brand_name, body)
            n.status, n.sent_at = "sent", timezone.now()
        except Exception as exc:  # keep going; failures are visible to staff
            log.exception("Notification failed")
            n.status, n.error = "failed", str(exc)[:500]
        n.save(update_fields=["status", "sent_at", "error"])
        sent.append(n)
    return sent


def in_quiet_hours(now):
    c = _cfg()
    start, end = c.quiet_hours_start, c.quiet_hours_end
    hour = timezone.localtime(now).hour
    return hour >= start or hour < end


def send_billing_reminders(now=None):
    """
    Reminder 2 days before the billing date, and on the day itself.
    Skipped for customers whose wallet will auto-renew them. Runs every 30 minutes;
    the dedupe key makes each reminder go out once per billing cycle.
    """
    from apps.billing.models import Subscription

    now = now or timezone.now()
    if in_quiet_hours(now):
        return 0
    days_before = _cfg().reminder_days_before
    paybill = _cfg().paybill_number
    sent = 0
    subs = Subscription.objects.select_related("customer", "plan", "scheduled_plan").filter(
        status=Subscription.Status.ACTIVE, expires_at__gt=now, expires_at__lte=now + timedelta(days=days_before)
    )
    for sub in subs:
        customer, plan = sub.customer, sub.scheduled_plan or sub.plan
        if customer.auto_renew and customer.wallet_balance >= plan.price:
            continue
        due_local = timezone.localtime(sub.expires_at)
        same_day = due_local.date() == timezone.localtime(now).date()
        kind = "reminder_due_today" if same_day else "reminder_due_soon"
        when = "today" if same_day else f"on {due_local:%a %d %b}"
        shortfall = max(plan.price - customer.wallet_balance, 0)
        body = (
            f"Hi {customer.full_name.split()[0]}, your {plan.name} internet renews {when} at {due_local:%H:%M}. "
            f"Pay KSh {shortfall:,.0f} to Paybill {paybill}, account {customer.account_number}, "
            f"or open the app to pay."
        )
        if notify(customer, kind, body, dedupe_key=f"{sub.pk}:{sub.expires_at.isoformat()}"):
            sent += 1
    return sent
