"""Reconciliation: any STK payment still pending after 3 minutes is checked directly with Safaricom."""
from datetime import timedelta

from django.utils import timezone

try:
    from celery import shared_task
except ImportError:
    def shared_task(fn):
        return fn

from .models import PaymentRequest
from .providers.mpesa import DarajaClient


@shared_task
def reconcile_pending_stk():
    now = timezone.now()
    client = DarajaClient()
    checked = 0
    for req in PaymentRequest.objects.filter(status="pending", checkout_id__isnull=False,
                                             created_at__lt=now - timedelta(minutes=3),
                                             created_at__gt=now - timedelta(hours=24))[:50]:
        try:
            result = client.stk_query(req.checkout_id)
        except Exception:
            continue
        code = str(result.get("ResultCode", ""))
        if code and code != "0":
            req.status, req.result = "failed", {"reason": result.get("ResultDesc", "")[:200]}
            req.save(update_fields=["status", "result", "updated_at"])
        elif code == "0":
            # Paid but the callback never arrived: flag for finance (the receipt number comes via C2B/statement).
            req.result = {**req.result, "query": "paid_without_callback"}
            req.save(update_fields=["result", "updated_at"])
        checked += 1
    return checked
