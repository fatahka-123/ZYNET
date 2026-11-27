import os

from django.conf import settings
from django.db import transaction
from django.http import FileResponse, Http404
from rest_framework import serializers
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.permissions import IsCustomer
from apps.audit.models import audit
from apps.notifications.services import notify

from .images import PhotoRejected, clean_photo
from .models import Ticket, TicketPhoto


class TicketInput(serializers.Serializer):
    category = serializers.ChoiceField(choices=Ticket.Category.choices)
    description = serializers.CharField(max_length=2000)


def ticket_json(t):
    return {
        "id": t.pk, "category": t.category, "description": t.description, "status": t.status,
        "created_at": t.created_at, "photos": [f"/api/support/photos/{p.pk}/" for p in t.photos.all()],
    }


@api_view(["GET", "POST"])
@permission_classes([IsCustomer])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def tickets(request):
    customer = request.user.customer
    if request.method == "GET":
        return Response([ticket_json(t) for t in customer.tickets.prefetch_related("photos")[:50]])

    data = TicketInput(data=request.data)
    data.is_valid(raise_exception=True)
    files = request.FILES.getlist("photos")
    if len(files) > settings.ISP["MAX_TICKET_PHOTOS"]:
        return Response({"detail": f"Attach at most {settings.ISP['MAX_TICKET_PHOTOS']} photos"}, status=400)
    cleaned = []
    for f in files:
        try:
            cleaned.append(clean_photo(f))
        except PhotoRejected as exc:
            return Response({"detail": f"{f.name[:40]}: {exc}"}, status=400)
    with transaction.atomic():
        ticket = Ticket.objects.create(customer=customer, **data.validated_data)
        for content, w, h in cleaned:
            TicketPhoto.objects.create(ticket=ticket, image=content, width=w, height=h)
    audit("ticket.created", f"ticket:{ticket.pk}", {"customer": customer.account_number, "photos": len(cleaned)}, actor=request.user)
    notify(customer, "ticket_created", f"We received your report #{ticket.pk}. We'll update you here and by SMS.")
    if cleaned and os.environ.get("ANTHROPIC_API_KEY") and os.environ.get("REDIS_URL"):
        from apps.assistant.tasks import summarize_ticket

        transaction.on_commit(lambda: summarize_ticket.delay(ticket.pk))
    return Response(ticket_json(ticket), status=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def photo(request, photo_id):
    """Photos are private: only the ticket's customer or support staff may open them."""
    p = TicketPhoto.objects.select_related("ticket__customer__user").filter(pk=photo_id).first()
    if not p:
        raise Http404
    user = request.user
    is_owner = p.ticket.customer.user_id == user.pk
    is_staff = user.role in ("owner", "admin", "support", "technician")
    if not (is_owner or is_staff):
        raise Http404
    resp = FileResponse(p.image.open("rb"), content_type="image/jpeg")
    resp["Cache-Control"] = "private, max-age=300"
    return resp
