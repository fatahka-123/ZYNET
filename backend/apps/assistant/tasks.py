try:
    from celery import shared_task
except ImportError:
    def shared_task(fn):
        return fn


@shared_task
def summarize_ticket(ticket_id):
    from apps.support.models import Ticket

    from .engine import summarize_ticket_photos

    t = Ticket.objects.filter(pk=ticket_id).first()
    return summarize_ticket_photos(t) if t else ""
