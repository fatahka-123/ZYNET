"""Technician app API."""
from datetime import timedelta

from django.db import transaction
from django.db.models import Avg
from django.utils import timezone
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
        "photos": j.photos.count(), "completed_at": j.completed_at,
    }


def _job_for(request, job_id):
    qs = InstallationJob.objects.select_related("customer", "plan", "site")
    if request.user.role == "technician":
        qs = qs.filter(technician=request.user)
    return qs.filter(pk=job_id).first()


@api_view(["GET"])
@permission_classes([Tech])
def my_jobs(request):
    """?view=open (default) | done | pool (unassigned jobs anyone can claim)."""
    view = request.query_params.get("view", "open")
    qs = InstallationJob.objects.select_related("customer", "plan", "site")
    if view == "pool":
        qs = qs.filter(technician__isnull=True, status=InstallationJob.Status.NEW)
    elif view == "done":
        qs = qs.filter(status=InstallationJob.Status.DONE, technician=request.user).order_by("-completed_at")[:50]
    else:
        # The technician app always shows the signed-in person's own jobs; admins see everyone's in Field jobs.
        qs = qs.exclude(status__in=["done", "cancelled"]).filter(technician=request.user)
    return Response([job_json(j) for j in qs[:100]])


@api_view(["POST"])
@permission_classes([Tech])
def job_claim(request, job_id):
    """Pick up an unassigned job from the pool (first to tap gets it)."""
    with transaction.atomic():
        j = InstallationJob.objects.select_for_update().filter(pk=job_id, technician__isnull=True,
                                                                 status=InstallationJob.Status.NEW).first()
        if not j:
            return Response({"detail": "Someone else already took this job"}, status=409)
        j.technician, j.status = request.user, InstallationJob.Status.ASSIGNED
        j.save(update_fields=["technician", "status"])
    audit("job.claimed", f"job:{j.pk}", {}, actor=request.user)
    return Response(job_json(j))


@api_view(["GET"])
@permission_classes([Tech])
def job_live(request, job_id):
    """After installing: is the customer actually online, and how fast?"""
    from apps.network.models import LiveSession

    j = _job_for(request, job_id)
    if not j:
        return Response(status=404)
    sub = getattr(j.customer, "subscription", None)
    s = LiveSession.objects.filter(customer=j.customer, kind="pppoe").order_by("-updated_at").first()
    fresh = bool(s and s.updated_at >= timezone.now() - timedelta(minutes=10))
    return Response({
        "online": fresh, "ip": s and s.ip_address, "down_mbps": round((s.rate_down_kbps if s else 0) / 1000, 1),
        "up_mbps": round((s.rate_up_kbps if s else 0) / 1000, 1), "plan_mbps": s and s.plan_down_mbps,
        "subscription": sub.status if sub else "none", "expires_at": sub and sub.expires_at,
        "pppoe_username": sub and sub.pppoe_username,
    })


@api_view(["GET"])
@permission_classes([Tech])
def summary(request):
    now = timezone.localtime()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week = today - timedelta(days=today.weekday())
    mine = InstallationJob.objects.filter(technician=request.user)
    done_week = mine.filter(status="done", completed_at__gte=week)
    return Response({
        "open": mine.exclude(status__in=["done", "cancelled"]).count(),
        "today": mine.exclude(status__in=["done", "cancelled"]).filter(scheduled_for__lt=today + timedelta(days=1)).count(),
        "done_today": mine.filter(status="done", completed_at__gte=today).count(),
        "done_week": done_week.count(),
        "avg_signal_week": round(done_week.aggregate(a=Avg("signal_dbm"))["a"] or 0) or None,
        "pool": InstallationJob.objects.filter(technician__isnull=True, status="new").count(),
        "devices_held": Device.objects.filter(holder=request.user).count(),
    })


def router_login(j):
    """The customer's network sign-in (PPPoE) for setting up their router. Created now if it doesn't exist yet."""
    from apps.billing.services import get_or_create_subscription
    from apps.plans.models import Plan

    plan = j.plan or j.customer.preferred_plan or Plan.objects.filter(is_hotspot=False, is_active=True).order_by("price").first()
    if not plan:
        return None
    sub = get_or_create_subscription(j.customer, plan)
    return {"username": sub.pppoe_username, "password": sub.pppoe_password, "plan": sub.plan.name,
            "speed": f"{sub.plan.download_mbps} Mbps", "status": sub.status}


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
    data = job_json(j)
    if j.status != "done" or request.user.role != "technician":
        data["router_login"] = router_login(j)
    return Response(data)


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
