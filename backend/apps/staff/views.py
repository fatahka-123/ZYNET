"""Admin dashboard API. Every endpoint checks the staff member's role."""
import csv
import io
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response

from apps.accounts.models import User
from apps.accounts.permissions import HasRole
from apps.agents.models import Agent, AgentSale
from apps.audit.models import AuditLog, audit
from apps.billing.models import Subscription
from apps.billing.services import activate_from_wallet, sync_radius
from apps.customers.models import Customer, WalletEntry
from apps.hotspot.models import Coupon, Voucher
from apps.hotspot.services import create_voucher
from apps.network.models import CustomerLink, Incident, Site
from apps.network.radius import backend as radius
from apps.network.services import open_incident, resolve_incident
from apps.notifications.services import notify
from apps.operations.models import Device, InstallationJob
from apps.payments.models import Payment, PaymentClaim
from apps.plans.models import Plan
from apps.support.models import Ticket, TicketMessage

Staff = HasRole.of("admin", "support", "finance", "technician")
Admin = HasRole.of("admin")
Finance = HasRole.of("admin", "finance")
Support = HasRole.of("admin", "support")


def monthly_value(plan):
    return plan.price * Decimal(720) / Decimal(plan.hours)


@api_view(["GET"])
@permission_classes([Staff])
def dashboard(request):
    now = timezone.now()
    today = timezone.localdate()
    subs = Subscription.objects.select_related("plan")
    active = [s for s in subs if s.status == "active"]
    paid_today = Payment.objects.filter(status="processed", received_at__date=today)
    since = now - timedelta(days=30)
    revenue = (Payment.objects.filter(status="processed", received_at__gte=since)
               .annotate(day=TruncDate("received_at")).values("day").annotate(total=Sum("amount")).order_by("day"))
    signups = (Customer.objects.filter(created_at__gte=since).annotate(day=TruncDate("created_at"))
               .values("day").annotate(n=Count("id")).order_by("day"))
    return Response({
        "subscribers": Customer.objects.count(),
        "active": len(active),
        "grace": subs.filter(status="grace").count(),
        "expired": subs.filter(status="expired").count(),
        "paused": subs.filter(status="paused").count(),
        "mrr": round(sum((monthly_value(s.plan) for s in active), Decimal(0))),
        "payments_today": {"count": paid_today.count(), "total": paid_today.aggregate(t=Sum("amount"))["t"] or 0},
        "unmatched_payments": Payment.objects.filter(status="unmatched").count(),
        "pending_claims": PaymentClaim.objects.filter(status="pending").count(),
        "routers": {s: n for s, n in CustomerLink.objects.filter(customer__subscription__status__in=["active", "grace"])
                    .values_list("status").annotate(n=Count("id"))},
        "open_tickets": Ticket.objects.exclude(status="resolved").count(),
        "pause_requests": __import__("apps.billing.models", fromlist=["PauseRequest"]).PauseRequest.objects.filter(status="pending").count(),
        "open_incidents": Incident.objects.exclude(status="resolved").count(),
        "alerts": {"open": __import__("apps.staff.models", fromlist=["Alert"]).Alert.objects.filter(status="open").count(),
                   "critical": __import__("apps.staff.models", fromlist=["Alert"]).Alert.objects.filter(status="open", severity="critical").count()},
        "sites": {"online": Site.objects.filter(is_online=True).count(), "offline": Site.objects.filter(is_online=False).count()},
        "jobs_today": InstallationJob.objects.filter(scheduled_for__date=today).count(),
        "active_vouchers": Voucher.objects.filter(status="active").count(),
        "revenue_30d": [{"day": r["day"], "total": r["total"]} for r in revenue],
        "signups_30d": [{"day": r["day"], "count": r["n"]} for r in signups],
        "plan_mix": list(Subscription.objects.filter(status="active").values("plan__name").annotate(n=Count("id")).order_by("-n")),
    })


@api_view(["GET"])
@permission_classes([Staff])
def analytics(request):
    """Churn risk and capacity: who might leave, and which towers need more capacity."""
    now = timezone.now()
    risky = []
    for c in Customer.objects.select_related("subscription__plan").filter(subscription__isnull=False)[:2000]:
        sub = c.subscription
        score, reasons = 0, []
        if sub.status == "expired" and sub.expires_at and sub.expires_at < now - timedelta(days=3):
            score += 50; reasons.append("expired over 3 days")
        elif sub.status in ("grace", "expired"):
            score += 25; reasons.append("recently expired")
        tickets = c.tickets.filter(created_at__gte=now - timedelta(days=30)).count()
        if tickets >= 2:
            score += 20; reasons.append(f"{tickets} tickets this month")
        if c.usage.filter(date__gte=now.date() - timedelta(days=7)).aggregate(t=Sum("download_mb"))["t"] in (None, 0) and sub.status == "active":
            score += 15; reasons.append("no usage this week")
        if score >= 25:
            risky.append({"account_number": c.account_number, "name": c.full_name, "phone": c.phone, "score": min(score, 100),
                          "reasons": reasons, "plan": sub.plan.name})
    capacity = [{"site": s.name, "customers": s.customers.count(), "load_percent": s.load_percent,
                 "recommendation": "Upgrade capacity" if s.load_percent >= 85 else "Monitor" if s.load_percent >= 60 else "Room to grow"}
                for s in Site.objects.exclude(kind="hotspot")]
    return Response({"churn_risk": sorted(risky, key=lambda r: -r["score"])[:100], "capacity": capacity})


# ---------- Customers ----------

class CustomerViewSet(viewsets.ViewSet):
    permission_classes = [Staff]

    def list(self, request):
        q = request.query_params.get("q", "").strip()
        status = request.query_params.get("status")
        qs = Customer.objects.select_related("subscription__plan", "site", "user").order_by("-created_at")
        if q:
            qs = qs.filter(Q(account_number__icontains=q) | Q(full_name__icontains=q) | Q(phone__icontains=q))
        if status:
            qs = qs.filter(subscription__status=status)
        page = max(int(request.query_params.get("page", 1)), 1)
        total = qs.count()
        rows = qs[(page - 1) * 50: page * 50]
        return Response({"total": total, "page": page, "results": [{
            "id": c.pk, "account_number": c.account_number, "name": c.full_name, "phone": c.phone,
            "wallet": c.wallet_balance, "site": c.site and c.site.name,
            "plan": getattr(getattr(c, "subscription", None), "plan", None) and c.subscription.plan.name,
            "status": "closed" if c.deletion_requested_at and not c.user.is_active else getattr(getattr(c, "subscription", None), "status", "none"),
            "expires_at": getattr(getattr(c, "subscription", None), "expires_at", None),
        } for c in rows]})

    def retrieve(self, request, pk=None):
        c = Customer.objects.filter(pk=pk).select_related("site").first()
        if not c:
            return Response(status=404)
        sub = Subscription.objects.filter(customer=c).select_related("plan").first()
        return Response({
            "id": c.pk, "account_number": c.account_number, "name": c.full_name, "phone": c.phone, "email": c.email,
            "address": c.installation_address, "wallet": c.wallet_balance, "site": c.site_id, "safe_browsing": c.safe_browsing,
            "created_at": c.created_at, "referred_by": c.referred_by and c.referred_by.account_number,
            "subscription": sub and {"plan": sub.plan.name, "status": sub.status, "expires_at": sub.expires_at,
                                     "pppoe_username": sub.pppoe_username},
            "payments": [{"id": p.pk, "date": p.received_at, "amount": p.amount, "provider": p.provider,
                          "ref": p.provider_txn_id, "method": p.match_method} for p in c.payments.all()[:30]],
            "wallet_entries": [{"date": e.created_at, "amount": e.amount, "kind": e.kind, "ref": e.reference}
                               for e in c.wallet_entries.all()[:30]],
            "tickets": [{"id": t.pk, "category": t.category, "status": t.status, "created_at": t.created_at} for t in c.tickets.all()[:20]],
            "devices": [{"serial": d.serial, "kind": d.kind, "model": d.model} for d in c.devices.all()],
        })

    @action(detail=True, methods=["post"])
    def suspend(self, request, pk=None):
        sub = Subscription.objects.filter(customer_id=pk).first()
        if not sub:
            return Response(status=404)
        sub.status = "suspended"
        sub.save(update_fields=["status", "updated_at"])
        radius().disable_user(sub.pppoe_username)
        audit("staff.suspend", sub.customer.account_number, {"reason": request.data.get("reason", "")}, actor=request.user)
        return Response({"status": "suspended"})

    @action(detail=True, methods=["post"])
    def reconnect(self, request, pk=None):
        sub = Subscription.objects.filter(customer_id=pk).select_related("customer").first()
        if not sub:
            return Response(status=404)
        if sub.expires_at and sub.expires_at > timezone.now():
            sub.status = "active"
            sub.save(update_fields=["status", "updated_at"])
            sync_radius(sub)
        else:
            sub.status = "expired"
            sub.save(update_fields=["status", "updated_at"])
            activate_from_wallet(sub.customer)
        audit("staff.reconnect", sub.customer.account_number, actor=request.user)
        sub.refresh_from_db()
        return Response({"status": sub.status})

    @action(detail=True, methods=["post"], permission_classes=[Finance])
    def credit(self, request, pk=None):
        c = Customer.objects.filter(pk=pk).first()
        try:
            amount = Decimal(str(request.data.get("amount")))
        except Exception:
            amount = Decimal(0)
        reason = str(request.data.get("reason", "")).strip()
        if not c or amount == 0 or not reason or abs(amount) > 20000:
            return Response({"detail": "Amount (max 20,000) and reason are required"}, status=400)
        try:
            c.adjust_wallet(amount, WalletEntry.Kind.ADJUSTMENT, f"staff:{request.user.username}")
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        audit("staff.wallet_adjust", c.account_number, {"amount": str(amount), "reason": reason}, actor=request.user)
        if amount > 0:
            activate_from_wallet(c)
        return Response({"wallet": c.wallet_balance})

    @action(detail=True, methods=["post"])
    def assign_site(self, request, pk=None):
        c = Customer.objects.filter(pk=pk).first()
        site = Site.objects.filter(pk=request.data.get("site")).first()
        if not c or not site:
            return Response(status=400)
        c.site = site
        c.save(update_fields=["site"])
        return Response({"site": site.name})


@api_view(["GET"])
@permission_classes([Finance])
def payments(request):
    qs = Payment.objects.select_related("customer")
    if request.query_params.get("status"):
        qs = qs.filter(status=request.query_params["status"])
    if request.query_params.get("provider"):
        qs = qs.filter(provider=request.query_params["provider"])
    if request.query_params.get("q"):
        q = request.query_params["q"]
        qs = qs.filter(Q(provider_txn_id__icontains=q) | Q(reference__icontains=q) | Q(payer_phone__icontains=q))
    return Response([{"id": p.pk, "date": p.received_at, "provider": p.provider, "txn": p.provider_txn_id, "amount": p.amount,
                      "payer": p.payer_name or p.payer_phone, "reference": p.reference, "status": p.status,
                      "method": p.match_method, "customer": p.customer and p.customer.account_number} for p in qs[:300]])


# ---------- Support ----------

@api_view(["GET"])
@permission_classes([Support])
def tickets(request):
    qs = Ticket.objects.select_related("customer", "assigned_to").prefetch_related("photos")
    if request.query_params.get("status"):
        qs = qs.filter(status=request.query_params["status"])
    else:
        qs = qs.exclude(status="resolved")
    return Response([{"id": t.pk, "customer": t.customer.full_name, "account": t.customer.account_number,
                      "category": t.category, "status": t.status, "priority": t.priority, "description": t.description,
                      "photos": [f"/api/support/photos/{p.pk}/" for p in t.photos.all()], "ai_summary": t.ai_summary,
                      "diagnosis": t.diagnosis, "assigned_to": t.assigned_to and t.assigned_to.username,
                      "created_at": t.created_at} for t in qs[:200]])


@api_view(["POST"])
@permission_classes([Support])
def ticket_update(request, ticket_id):
    t = Ticket.objects.filter(pk=ticket_id).select_related("customer").first()
    if not t:
        return Response(status=404)
    if request.data.get("status") in dict(Ticket.Status.choices):
        t.status = request.data["status"]
    if request.data.get("priority") in ("low", "normal", "high", "urgent"):
        t.priority = request.data["priority"]
    if request.data.get("assign_to"):
        t.assigned_to = User.objects.filter(username=request.data["assign_to"]).exclude(role="customer").first()
    t.save()
    reply = str(request.data.get("reply", "")).strip()
    if reply:
        TicketMessage.objects.create(ticket=t, author=request.user, body=reply[:4000])
        notify(t.customer, "ticket_reply", f"Zynet support replied on ticket #{t.pk}: {reply[:120]}")
    if request.data.get("book_visit"):
        job = InstallationJob.objects.create(customer=t.customer, kind="repair", ticket=t, site=t.customer.site,
                                             address=t.customer.installation_address, notes=t.description[:500])
        t.status = "field_visit"
        t.save(update_fields=["status"])
        from apps.operations.services import auto_assign

        tech = auto_assign(job)
        return Response({"status": t.status, "job_id": job.pk, "technician": tech and tech.username})
    audit("staff.ticket_update", f"ticket:{t.pk}", {"status": t.status}, actor=request.user)
    return Response({"status": t.status})


# ---------- Catalogue: plans, coupons, vouchers ----------

class PlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Plan
        fields = "__all__"


class PlanViewSet(viewsets.ModelViewSet):
    queryset = Plan.objects.all()
    serializer_class = PlanSerializer
    permission_classes = [Admin]


class CouponSerializer(serializers.ModelSerializer):
    class Meta:
        model = Coupon
        fields = "__all__"
        read_only_fields = ["used_count"]


class CouponViewSet(viewsets.ModelViewSet):
    queryset = Coupon.objects.all().order_by("-id")
    serializer_class = CouponSerializer
    permission_classes = [Admin]


@api_view(["POST"])
@permission_classes([Admin])
def voucher_batch(request):
    """Generate printable vouchers for events, cafes or agents. Codes are returned once as CSV."""
    plan = Plan.objects.filter(code=request.data.get("plan", ""), is_hotspot=True).first()
    try:
        count = min(int(request.data.get("count", 0)), 500)
    except (TypeError, ValueError):
        count = 0
    if not plan or count < 1:
        return Response({"detail": "Choose a hotspot plan and a count (1-500)"}, status=400)
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["code", "package", "price_ksh"])
    for _ in range(count):
        _, code = create_voucher(plan, sold_via="batch")
        w.writerow([code, plan.name, plan.price])
    audit("staff.voucher_batch", plan.code, {"count": count}, actor=request.user)
    resp = HttpResponse(out.getvalue(), content_type="text/csv")
    resp["Content-Disposition"] = f'attachment; filename="zynet-vouchers-{plan.code}.csv"'
    return resp


# ---------- Network ----------

class SiteSerializer(serializers.ModelSerializer):
    load_percent = serializers.IntegerField(read_only=True)
    customer_count = serializers.SerializerMethodField()

    class Meta:
        model = Site
        exclude = ["heartbeat_token"]

    def get_customer_count(self, obj):
        return obj.customers.count()


class SiteViewSet(viewsets.ModelViewSet):
    queryset = Site.objects.all()
    serializer_class = SiteSerializer

    def get_permissions(self):
        # Every staff member can see sites; only admins create, change or read router tokens.
        if self.action in ("list", "retrieve"):
            return [Staff()]
        return [Admin()]

    @action(detail=True, methods=["get"])
    def heartbeat_token(self, request, pk=None):
        site = self.get_object()
        audit("staff.view_site_token", site.name, actor=request.user)
        return Response({"token": site.heartbeat_token})


@api_view(["GET", "POST"])
@permission_classes([HasRole.of("admin", "support", "technician")])
def incidents(request):
    if request.method == "POST":
        sites = list(Site.objects.filter(pk__in=request.data.get("sites", [])))
        if not sites or not request.data.get("title"):
            return Response({"detail": "Title and at least one site"}, status=400)
        inc = open_incident(sites, str(request.data["title"])[:120], str(request.data.get("note", ""))[:1000])
        return Response({"id": inc.pk}, status=201)
    return Response([{"id": i.pk, "title": i.title, "status": i.status, "severity": i.severity, "auto": i.auto_detected,
                      "started_at": i.started_at, "resolved_at": i.resolved_at, "credited_hours": i.credited_hours,
                      "sites": [s.name for s in i.sites.all()]} for i in Incident.objects.prefetch_related("sites")[:100]])


@api_view(["POST"])
@permission_classes([HasRole.of("admin", "support", "technician")])
def incident_resolve(request, incident_id):
    inc = Incident.objects.filter(pk=incident_id).first()
    if not inc:
        return Response(status=404)
    resolve_incident(inc)
    return Response({"status": inc.status, "credited_hours": inc.credited_hours})


# ---------- Field operations ----------

@api_view(["GET", "POST"])
@permission_classes([HasRole.of("admin", "support")])
def jobs(request):
    if request.method == "POST":
        c = Customer.objects.filter(account_number__iexact=request.data.get("account_number", "")).first()
        if not c:
            return Response({"detail": "Unknown account"}, status=400)
        tech = User.objects.filter(username=request.data.get("technician", ""), role="technician").first()
        job = InstallationJob.objects.create(
            customer=c, kind=request.data.get("kind", "install"), technician=tech, status="assigned" if tech else "new",
            plan=Plan.objects.filter(code=request.data.get("plan", "")).first() or c.preferred_plan,
            site=Site.objects.filter(pk=request.data.get("site")).first() or c.site,
            scheduled_for=request.data.get("scheduled_for") or None, address=c.installation_address,
            latitude=c.latitude, longitude=c.longitude, notes=str(request.data.get("notes", ""))[:2000])
        from apps.operations.services import auto_assign

        auto_assign(job)
        return Response({"id": job.pk, "technician": job.technician and job.technician.username}, status=201)
    qs = InstallationJob.objects.select_related("customer", "technician", "plan")
    if request.query_params.get("status"):
        qs = qs.filter(status=request.query_params["status"])
    return Response([{"id": j.pk, "kind": j.kind, "status": j.status, "customer": j.customer.full_name,
                      "account": j.customer.account_number, "technician": j.technician and j.technician.username,
                      "scheduled_for": j.scheduled_for, "address": j.address, "plan": j.plan and j.plan.name}
                     for j in qs[:300]])


@api_view(["POST"])
@permission_classes([HasRole.of("admin", "support")])
def job_assign(request, job_id):
    j = InstallationJob.objects.filter(pk=job_id).first()
    tech = User.objects.filter(username=request.data.get("technician", ""), role="technician").first()
    if not j or not tech:
        return Response({"detail": "Unknown job or technician"}, status=400)
    j.technician, j.status = tech, "assigned"
    if request.data.get("scheduled_for"):
        j.scheduled_for = request.data["scheduled_for"]
    j.save()
    return Response({"status": j.status})


@api_view(["GET"])
@permission_classes([Staff])
def devices(request):
    qs = Device.objects.select_related("customer")
    if request.query_params.get("status"):
        qs = qs.filter(status=request.query_params["status"])
    return Response([{"serial": d.serial, "kind": d.kind, "model": d.model, "status": d.status,
                      "customer": d.customer and d.customer.account_number, "managed": d.is_managed} for d in qs[:500]])


@api_view(["GET"])
@permission_classes([Staff])
def staff_users(request):
    return Response([{"username": u.username, "name": u.get_full_name(), "role": u.role}
                     for u in User.objects.exclude(role="customer").filter(is_active=True)])


# ---------- Agents ----------

@api_view(["GET", "POST"])
@permission_classes([Finance])
def agents(request):
    if request.method == "POST":
        phone = request.data.get("phone", "")
        from apps.customers.models import normalize_phone

        phone = normalize_phone(phone)
        if not phone or not request.data.get("business_name"):
            return Response({"detail": "Business name and phone required"}, status=400)
        user, _ = User.objects.get_or_create(username=f"agent-{phone}", defaults={"role": "agent"})
        user.role = "agent"
        if not User.objects.filter(phone=phone).exclude(pk=user.pk).exists():
            user.phone = phone  # lets the agent sign in with an SMS code
        user.set_unusable_password()
        user.save()
        a, _ = Agent.objects.get_or_create(user=user, defaults={"business_name": request.data["business_name"][:120],
                                                                "location": str(request.data.get("location", ""))[:120]})
        return Response({"id": a.pk, "login": user.username}, status=201)
    return Response([{"id": a.pk, "business_name": a.business_name, "location": a.location, "float": a.float_balance,
                      "commission_earned": a.commission_earned, "sales": a.sales.count(), "active": a.is_active}
                     for a in Agent.objects.all()])


@api_view(["POST"])
@permission_classes([Finance])
def agent_topup(request, agent_id):
    a = Agent.objects.filter(pk=agent_id).first()
    try:
        amount = Decimal(str(request.data.get("amount")))
    except Exception:
        amount = Decimal(0)
    if not a or amount <= 0:
        return Response(status=400)
    a.float_balance += amount
    a.save(update_fields=["float_balance"])
    AgentSale.objects.create(agent=a, kind="float_topup", amount=amount, reference=str(request.data.get("reference", ""))[:80])
    audit("staff.agent_topup", a.business_name, {"amount": str(amount)}, actor=request.user)
    return Response({"float": a.float_balance})


# ---------- Audit ----------

@api_view(["GET"])
@permission_classes([Admin])
def audit_log(request):
    qs = AuditLog.objects.all()
    if request.query_params.get("action"):
        qs = qs.filter(action__startswith=request.query_params["action"])
    return Response([{"at": a.at, "who": a.actor_label, "action": a.action, "target": a.target, "data": a.data, "ip": a.ip}
                     for a in qs[:300]])


# ---------- Pause requests ----------

@api_view(["GET"])
@permission_classes([HasRole.of("admin", "support")])
def pause_requests(request):
    from apps.billing.models import PauseRequest

    qs = PauseRequest.objects.select_related("customer", "decided_by")
    status = request.query_params.get("status", "pending")
    if status != "all":
        qs = qs.filter(status=status)
    return Response([{"id": r.pk, "customer": r.customer.full_name, "account": r.customer.account_number,
                      "phone": r.customer.phone, "days": r.days, "start_date": r.start_date, "reason": r.reason,
                      "status": r.status, "decided_by": r.decided_by and r.decided_by.username, "staff_note": r.staff_note,
                      "created_at": r.created_at} for r in qs[:200]])


@api_view(["POST"])
@permission_classes([Admin])
def pause_decide(request, request_id):
    """Only admins (and the owner) approve or decline pauses."""
    from apps.billing.models import PauseRequest
    from apps.billing.services import decide_pause

    r = PauseRequest.objects.filter(pk=request_id).select_related("customer").first()
    if not r:
        return Response(status=404)
    decision = request.data.get("decision")
    if decision not in ("approve", "reject"):
        return Response({"detail": "decision must be approve or reject"}, status=400)
    try:
        r = decide_pause(r, decision == "approve", request.user, str(request.data.get("note", "")))
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=400)
    return Response({"status": r.status})


# ---------- Settings ----------

class BusinessSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        from apps.staff.models import BusinessSettings

        model = BusinessSettings
        exclude = ["id"]
        read_only_fields = ["updated_at"]

    def validate(self, data):
        if not 0 <= data.get("quiet_hours_start", 21) <= 23 or not 0 <= data.get("quiet_hours_end", 7) <= 23:
            raise serializers.ValidationError("Quiet hours must be between 0 and 23")
        if not 50 <= data.get("low_data_percent", 80) <= 99:
            raise serializers.ValidationError("Low-data warning must be between 50% and 99%")
        return data


@api_view(["GET", "PUT"])
@permission_classes([Staff])
def business_settings(request):
    from apps.staff.config import cfg

    obj = cfg()
    if request.method == "PUT":
        if request.user.role not in ("admin", "owner"):
            return Response({"detail": "Only admins can change settings"}, status=403)
        s = BusinessSettingsSerializer(obj, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        audit("staff.settings_changed", "business", {k: str(v) for k, v in s.validated_data.items()}, actor=request.user)
        obj = cfg()
    return Response(BusinessSettingsSerializer(obj).data)


@api_view(["GET", "PATCH"])
@permission_classes([HasRole.of("admin", "support", "finance", "technician", "agent")])
def staff_me(request):
    u = request.user
    if request.method == "PATCH":
        if "name" in request.data:
            parts = str(request.data["name"]).strip().split(" ", 1)
            u.first_name, u.last_name = parts[0][:150], (parts[1] if len(parts) > 1 else "")[:150]
        if "email" in request.data:
            u.email = str(request.data["email"]).strip()[:254]
        u.save()
    return Response({"username": u.username, "name": u.get_full_name(), "role": u.role, "email": u.email, "phone": u.phone})


# ---------- Alerts ----------

@api_view(["GET"])
@permission_classes([Staff])
def alerts(request):
    from apps.staff.models import Alert

    status = request.query_params.get("status", "active")
    qs = Alert.objects.all()
    if status == "active":
        qs = qs.exclude(status="resolved")
    elif status != "all":
        qs = qs.filter(status=status)
    rows = list(qs[:200])
    return Response({
        "counts": {"critical": Alert.objects.filter(status="open", severity="critical").count(),
                   "open": Alert.objects.filter(status="open").count()},
        "alerts": [{"id": a.pk, "kind": a.kind, "severity": a.severity, "title": a.title, "detail": a.detail, "link": a.link,
                    "status": a.status, "count": a.count, "created_at": a.created_at, "last_seen_at": a.last_seen_at,
                    "acknowledged_by": a.acknowledged_by and a.acknowledged_by.username} for a in rows],
    })


@api_view(["POST"])
@permission_classes([HasRole.of("admin", "support", "finance", "technician")])
def alert_action(request, alert_id):
    from apps.staff.models import Alert

    a = Alert.objects.filter(pk=alert_id).first()
    if not a:
        return Response(status=404)
    action = request.data.get("action")
    if action == "acknowledge":
        a.status, a.acknowledged_by = "acknowledged", request.user
    elif action == "resolve":
        a.status, a.resolved_at = "resolved", timezone.now()
    else:
        return Response({"detail": "action must be acknowledge or resolve"}, status=400)
    a.save()
    audit(f"alert.{action}", a.title, actor=request.user)
    return Response({"status": a.status})


# ---------- Live network ----------

@api_view(["GET"])
@permission_classes([Staff])
def noc(request):
    from apps.network.services import noc_snapshot

    return Response(noc_snapshot(int(request.query_params.get("hours", 6))))


# ---------- People: customers ----------

@api_view(["POST"])
@permission_classes([HasRole.of("admin", "support")])
def customer_register(request):
    """Staff register a home customer. They get an SMS with their account number and set their own password by SMS code."""
    from apps.billing.services import get_or_create_subscription
    from apps.customers.models import normalize_phone
    from apps.notifications.services import _sms_backend

    phone = normalize_phone(request.data.get("phone", ""))
    name = str(request.data.get("full_name", "")).strip()[:120]
    if not phone or not name:
        return Response({"detail": "Full name and a valid phone number are required"}, status=400)
    if User.objects.filter(phone=phone).exists() or Customer.objects.filter(phone=phone).exists():
        return Response({"detail": "That phone number is already registered"}, status=400)
    user = User.objects.create_user(username=phone, phone=phone, email=str(request.data.get("email", ""))[:254])
    user.set_unusable_password()
    user.save()
    c = Customer.objects.create(
        user=user, full_name=name, phone=phone, email=user.email,
        installation_address=str(request.data.get("address", ""))[:255],
        site=Site.objects.filter(pk=request.data.get("site") or None).first())
    plan = Plan.objects.filter(code=request.data.get("plan", ""), is_hotspot=False).first()
    if plan:
        c.preferred_plan = plan
        c.save(update_fields=["preferred_plan"])
        get_or_create_subscription(c, plan)
    _sms_backend().send(phone, f"Karibu Zynet, {name.split()[0]}! Your account number is {c.account_number}. "
                               "Open zynet.co.ke, choose Sign in, then SMS code to set your password.")
    audit("staff.customer_registered", c.account_number, actor=request.user)
    return Response({"id": c.pk, "account_number": c.account_number}, status=201)


@api_view(["DELETE"])
@permission_classes([Admin])
def customer_delete(request, customer_id):
    """
    Admins remove a customer. With no payment history the record is deleted completely. With payments,
    the account is closed instead: sign-in disabled, internet cut, personal details removed, but money
    records kept (required for accounting and KRA).
    """
    from rest_framework.authtoken.models import Token

    c = Customer.objects.filter(pk=customer_id).select_related("user").first()
    if not c:
        return Response(status=404)
    acct = c.account_number
    sub = Subscription.objects.filter(customer=c).first()
    if sub:
        radius().disable_user(sub.pppoe_username)
    if not c.payments.exists() and not c.wallet_entries.exists():
        c.user.delete()  # removes the customer, subscription, tickets
        audit("staff.customer_deleted", acct, {"mode": "deleted"}, actor=request.user)
        return Response({"mode": "deleted"})
    if sub:
        sub.status = "suspended"
        sub.save(update_fields=["status", "updated_at"])
    Token.objects.filter(user=c.user).delete()
    u = c.user
    u.is_active, u.email, u.phone = False, "", None
    u.username = f"closed-{acct.lower()}"
    u.set_unusable_password()
    u.save()
    c.full_name, c.email, c.installation_address = "Closed account", "", ""
    c.phone = f"closed-{c.pk}"
    c.latitude = c.longitude = None
    c.deletion_requested_at = timezone.now()
    c.save()
    audit("staff.customer_deleted", acct, {"mode": "closed"}, actor=request.user)
    return Response({"mode": "closed"})


# ---------- People: team (technicians, support, finance, admins) ----------

TEAM_ROLES = ("technician", "support", "finance", "admin")


@api_view(["GET", "POST"])
@permission_classes([Admin])
def team(request):
    from apps.customers.models import normalize_phone
    from apps.notifications.services import _sms_backend

    if request.method == "GET":
        from apps.operations.models import InstallationJob

        rows = User.objects.filter(role__in=TEAM_ROLES + ("owner",)).order_by("-is_active", "role", "username")
        return Response([{"username": u.username, "name": u.get_full_name(), "role": u.role, "phone": u.phone, "email": u.email,
                          "active": u.is_active, "last_login": u.last_login,
                          "open_jobs": InstallationJob.objects.filter(technician=u).exclude(status__in=["done", "cancelled"]).count()}
                         for u in rows])
    role = request.data.get("role")
    username = str(request.data.get("username", "")).strip().lower()[:40]
    phone = normalize_phone(request.data.get("phone", ""))
    if role not in TEAM_ROLES or not username or not phone:
        return Response({"detail": "Username, a valid phone and a role (technician, support, finance, admin) are required"}, status=400)
    if User.objects.filter(username=username).exists() or User.objects.filter(phone=phone).exists():
        return Response({"detail": "That username or phone is already in use"}, status=400)
    parts = str(request.data.get("name", "")).strip().split(" ", 1)
    u = User.objects.create_user(username=username, phone=phone, email=str(request.data.get("email", ""))[:254], role=role,
                                 first_name=parts[0][:150], last_name=(parts[1] if len(parts) > 1 else "")[:150])
    u.set_unusable_password()
    u.save()
    _sms_backend().send(phone, f"You've been added to the Zynet team as {role}. Username: {username}. "
                               "Open zynet.co.ke, Sign in, then SMS code to set your password.")
    audit("staff.team_added", username, {"role": role}, actor=request.user)
    return Response({"username": username}, status=201)


@api_view(["DELETE", "PATCH"])
@permission_classes([Admin])
def team_member(request, username):
    from rest_framework.authtoken.models import Token

    u = User.objects.filter(username=username, role__in=TEAM_ROLES).first()
    if not u:
        return Response({"detail": "Not found (the owner account can't be removed here)"}, status=404)
    if u == request.user:
        return Response({"detail": "You can't remove your own account"}, status=400)
    if request.method == "PATCH":
        if request.data.get("role") in TEAM_ROLES:
            u.role = request.data["role"]
        if "active" in request.data:
            u.is_active = bool(request.data["active"])
        u.save()
        audit("staff.team_changed", username, {"role": u.role, "active": u.is_active}, actor=request.user)
        return Response({"role": u.role, "active": u.is_active})
    from apps.operations.models import InstallationJob

    InstallationJob.objects.filter(technician=u).exclude(status__in=["done", "cancelled"]).update(technician=None, status="new")
    Token.objects.filter(user=u).delete()
    u.is_active = False  # kept (inactive) so the audit trail still shows who did what
    u.set_unusable_password()
    u.save()
    audit("staff.team_removed", username, actor=request.user)
    return Response({"removed": username, "jobs_unassigned": True})


@api_view(["DELETE"])
@permission_classes([Admin])
def agent_delete(request, agent_id):
    from rest_framework.authtoken.models import Token

    a = Agent.objects.filter(pk=agent_id).select_related("user").first()
    if not a:
        return Response(status=404)
    a.is_active = False
    a.save(update_fields=["is_active"])
    Token.objects.filter(user=a.user).delete()
    a.user.is_active = False
    a.user.save(update_fields=["is_active"])
    audit("staff.agent_removed", a.business_name, {"float_left": str(a.float_balance)}, actor=request.user)
    return Response({"removed": a.business_name, "float_to_refund": a.float_balance})


@api_view(["GET", "PATCH"])
@permission_classes([Staff])
def coverage_demand(request):
    """'Bring Zynet here' requests, grouped into ~1 km areas so you can see where to build next."""
    from apps.network.models import CoverageRequest

    if request.method == "PATCH":
        CoverageRequest.objects.filter(pk__in=request.data.get("ids", [])).update(contacted=True)
        return Response({"ok": True})
    groups = {}
    rows = list(CoverageRequest.objects.order_by("-created_at")[:2000])
    for r in rows:
        key = (round(float(r.latitude), 2), round(float(r.longitude), 2))
        g = groups.setdefault(key, {"lat": key[0], "lng": key[1], "count": 0, "areas": set(), "home": 0, "business": 0, "hotspot": 0})
        g["count"] += 1
        g[r.wants if r.wants in ("home", "business", "hotspot") else "home"] += 1
        if r.area:
            g["areas"].add(r.area)
    ranked = sorted(groups.values(), key=lambda g: -g["count"])
    for g in ranked:
        g["areas"] = sorted(g["areas"])[:5]
    return Response({"areas": ranked[:50], "requests": [
        {"id": r.pk, "name": r.name, "phone": r.phone, "area": r.area, "wants": r.wants, "lat": r.latitude, "lng": r.longitude,
         "at": r.created_at, "contacted": r.contacted} for r in rows[:200]]})


# ---------- Sponsored Wi-Fi campaigns ----------

def sponsor_json(sp):
    return {"id": sp.pk, "name": sp.name, "message": sp.message, "link": sp.link, "plan": sp.plan.code,
            "plan_name": sp.plan.name, "max_claims": sp.max_claims, "claims": sp.claims, "views": sp.views,
            "price_per_claim": sp.price_per_claim, "amount_due": sp.claims * sp.price_per_claim,
            "starts_on": sp.starts_on, "ends_on": sp.ends_on, "is_active": sp.is_active,
            "sites": [s.name for s in sp.sites.all()],
            "conversion": round(sp.claims / sp.views * 100, 1) if sp.views else 0}


@api_view(["GET", "POST"])
@permission_classes([Admin])
def sponsors(request):
    from apps.hotspot.models import Sponsorship

    if request.method == "GET":
        return Response([sponsor_json(s) for s in Sponsorship.objects.select_related("plan").prefetch_related("sites")])
    d = request.data
    plan = Plan.objects.filter(code=d.get("plan", ""), is_hotspot=True).first()
    name, message = str(d.get("name", "")).strip()[:80], str(d.get("message", "")).strip()[:160]
    if not plan or not name or not message or not d.get("starts_on") or not d.get("ends_on"):
        return Response({"detail": "Sponsor name, message, free package and dates are required"}, status=400)
    try:
        sp = Sponsorship.objects.create(
            name=name, message=message, link=str(d.get("link", ""))[:200], plan=plan,
            max_claims=int(d.get("max_claims") or 500), price_per_claim=Decimal(str(d.get("price_per_claim") or 5)),
            starts_on=d["starts_on"], ends_on=d["ends_on"])
    except Exception:
        return Response({"detail": "Check the numbers and dates"}, status=400)
    if d.get("sites"):
        sp.sites.set(Site.objects.filter(pk__in=d.get("sites")))
    audit("staff.sponsor_created", name, {"plan": plan.code, "max": sp.max_claims}, actor=request.user)
    return Response(sponsor_json(sp), status=201)


@api_view(["PATCH"])
@permission_classes([Admin])
def sponsor_detail(request, sponsor_id):
    from apps.hotspot.models import Sponsorship

    sp = Sponsorship.objects.filter(pk=sponsor_id).first()
    if not sp:
        return Response(status=404)
    if "is_active" in request.data:
        sp.is_active = bool(request.data["is_active"])
    if request.data.get("add_claims"):
        sp.max_claims += max(0, int(request.data["add_claims"]))
    sp.save()
    return Response(sponsor_json(sp))


# ---------- Equipment on instalments (staff) ----------

@api_view(["GET", "POST"])
@permission_classes([Finance])
def customer_equipment(request, customer_id):
    from apps.billing.services import create_equipment_plan
    from apps.customers.views_more import equipment_json

    c = Customer.objects.filter(pk=customer_id).first()
    if not c:
        return Response(status=404)
    if request.method == "POST":
        try:
            ep = create_equipment_plan(c, str(request.data.get("item", "Router")), request.data.get("total"),
                                       request.data.get("months") or 0, request.data.get("deposit") or 0, actor=request.user)
        except (ValueError, TypeError, ArithmeticError) as exc:
            return Response({"detail": str(exc) or "Check the numbers"}, status=400)
        audit("staff.equipment_plan", c.account_number, {"item": ep.item, "total": str(ep.total)}, actor=request.user)
        return Response(equipment_json(ep), status=201)
    return Response([equipment_json(e) for e in c.equipment_plans.order_by("-created_at")])


@api_view(["GET"])
@permission_classes([Finance])
def equipment_overview(request):
    from apps.billing.models import EquipmentPlan
    from apps.customers.views_more import equipment_json

    rows = []
    today = timezone.localdate()
    for ep in EquipmentPlan.objects.select_related("customer").order_by("next_due"):
        r = equipment_json(ep)
        r.update(customer=ep.customer.full_name, account=ep.customer.account_number, customer_id=ep.customer_id,
                 overdue=ep.status == "active" and ep.next_due < today)
        rows.append(r)
    active = [r for r in rows if r["status"] == "active"]
    return Response({"plans": rows, "outstanding": sum((r["balance"] for r in active), Decimal(0)),
                     "overdue": sum(1 for r in active if r["overdue"]), "active": len(active)})
