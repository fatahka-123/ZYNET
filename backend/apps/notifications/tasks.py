try:
    from celery import shared_task
except ImportError:
    def shared_task(fn):
        return fn

from .services import send_billing_reminders as _send


@shared_task
def send_billing_reminders():
    return _send()
