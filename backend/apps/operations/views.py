"""Technician app API."""
from django.db import transaction
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.accounts.permissions import HasRole
from apps.audit.models import audit
from apps.network.models import Site
from apps.support.images import PhotoRejected, clean_photo

from .models import Device, InstallationJob, JobPhoto, SiteCheck
from .services import complete_job

Tech = HasRole.of("technician", "admin")


def job_json(j):
    c = j.customer
    return {
        "id": j.pk, "kind": j.kind, "status": j.status, "scheduled_for": j.scheduled_for,
        "customer": {"name": c.full_name, "phone": c.phone, "account_number": c.account_number},
        "address": j.address, "lat": j.latitude, "lng": j.longitude, "plan": j.plan and j.plan.name,
        "site": j.site and j.site.name, "notes": j.notes, "signal_dbm": j.signal_dbm, "ccq_percent": j.ccq_percent,
        "cpe": j.cpe and j.cpe.serial, "router": j.router and j.router.serial, "ticket_id": j.ticket_id,
        "photos": j.photos.count(),
    }


def _job_for(request, job_id):
    qs = InstallationJob.objects.select_related("customer", "plan", "site")
    if request.user.role == "technician":
        qs = qs.filter(technician=request.user)
    return qs.filter(pk=job_id).first()


@api_view(["GET"])
@permission_classes([Tech])
def my_jobs(request):
    qs = InstallationJob.objects.select_related("customer", "plan", "site").exclude(status__in=["done", "cancelled"])
    if request.user.role == "technician":
        qs = qs.filter(technician=request.user)
    return Response([job_json(j) for j in qs[:100]])


@api_view(["GET", "PATCH"])
@permission_classes([Tech])
def job_detail(request, job_id):
    j = _job_for(request, job_id)
    if not j:
        return Response(status=404)
    if request.method == "PATCH":
        status = request.data.get("status")
        if status in ("en_route", "on_site", "assigned"):
            j.status = status
        if "notes" in request.data:
            j.notes = str(request.data["notes"])[:2000]
        j.save()
        if status == "en_route":
            from apps.notifications.services import notify

            notify(j.customer, "tech_en_route", "Your Zynet technician is on the way.", dedupe_key=f"enroute:{j.pk}")
    return Response(job_json(j))


@api_view(["POST"])
@permission_classes([Tech])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def job_complete(request, job_id):
    j = _job_for(request, job_id)
    if not j:
        return Response(status=404)
    photos = []
    for f in request.FILES.getlist("photos")[:6]:
        try:
            photos.append(clean_photo(f))
        except PhotoRejected as exc:
            return Response({"detail": str(exc)}, status=400)
    def num(key):
        try:
            return int(request.data.get(key)) if request.data.get(key) not in (None, "") else None
        except ValueError:
            return None
    try:
        with transaction.atomic():
            for content, w, h in photos:
                JobPhoto.objects.create(job=j, image=content, width=w, height=h)
            complete_job(j, request.user, request.data.get("cpe_serial", ""), request.data.get("router_serial", ""),
                         num("signal_dbm"), num("ccq_percent"), str(request.data.get("notes", ""))[:2000])
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=400)
    j.refresh_from_db()
    return Response(job_json(j))


@api_view(["GET", "POST"])
@permission_classes([Tech])
def inventory(request):
    """GET ?serial= looks up a scanned QR code. POST scans a device in or changes its status."""
    if request.method == "GET":
        serial = request.query_params.get("serial")
        qs = Device.objects.filter(serial=serial) if serial else Device.objects.filter(holder=request.user)
        return Response([{"serial": d.serial, "kind": d.kind, "model": d.model, "status": d.status,
                          "customer": d.customer and d.customer.account_number} for d in qs[:200]])
    serial = str(request.data.get("serial", "")).strip()[:60]
    if not serial:
        return Response({"detail": "Scan or type a serial"}, status=400)
    d, created = Device.objects.get_or_create(serial=serial, defaults={
        "kind": request.data.get("kind", "cpe"), "model": str(request.data.get("model", ""))[:60]})
    status = request.data.get("status")
    if status in ("with_tech", "faulty", "returned", "in_stock"):
        d.status = status
        d.holder = request.user if status == "with_tech" else None
        d.save()
    audit("device.scanned", serial, {"status": d.status, "created": created}, actor=request.user)
    return Response({"serial": d.serial, "status": d.status, "created": created})


@api_view(["POST"])
@permission_classes([Tech])
def site_check(request, site_id):
    site = Site.objects.filter(pk=site_id).first()
    if not site:
        return Response(status=404)
    sc = SiteCheck.objects.create(
        site=site, technician=request.user, power_ok=bool(request.data.get("power_ok", True)),
        battery_percent=request.data.get("battery_percent") or None, links_ok=bool(request.data.get("links_ok", True)),
        notes=str(request.data.get("notes", ""))[:2000])
    return Response({"id": sc.pk}, status=201)


@api_view(["GET"])
@permission_classes([Tech])
def sites(request):
    return Response([{"id": s.pk, "name": s.name, "kind": s.kind, "online": s.is_online, "battery": s.battery_percent,
                      "power": s.power_source, "lat": s.latitude, "lng": s.longitude, "load_percent": s.load_percent}
                     for s in Site.objects.all()])
