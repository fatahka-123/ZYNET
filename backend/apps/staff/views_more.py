"""Admin tools: bank claim review, messages to customers, hotspot code management, reports and search."""
import csv
import io
import uuid
from datetime import timedelta

from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.accounts.permissions import HasRole
from apps.audit.models import audit
from apps.billing.models import Subscription
from apps.customers.models import Customer
from apps.hotspot.models import Voucher
from apps.notifications.services import notify
from apps.payments.models import Payment, PaymentClaim
from apps.support.models import Ticket

Staff = HasRole.of("admin", "support", "finance", "technician")
Admin = HasRole.of("admin")
Finance = HasRole.of("admin", "finance")
Support = HasRole.of("admin", "support")


# ---------- Bank transaction-ID claims ----------

@api_view(["GET"])
@permission_classes([Finance])
def claims(request):
    status = request.query_params.get("status", "pending")
    qs = PaymentClaim.objects.select_related("customer", "payment")
    if status != "all":
        qs = qs.filter(status=status)
    return Response([{"id": c.pk, "customer": c.customer.full_name, "account": c.customer.account_number,
                      "customer_id": c.customer_id, "provider": c.provider, "txn_id": c.txn_id, "amount": c.amount,
                      "status": c.status, "note": c.note, "created_at": c.created_at, "resolved_at": c.resolved_at}
                     for c in qs[:200]])


@api_view(["POST"])
@permission_classes([Finance])
def claim_decide(request, claim_id):
    """Finance checked the bank statement: confirm the money (customer is credited and switched on) or decline."""
    from apps.payments.matching import ingest_payment

    claim = PaymentClaim.objects.select_related("customer").filter(pk=claim_id, status="pending").first()
    if not claim:
        return Response({"detail": "This claim was already handled"}, status=404)
    if request.data.get("action") == "verify":
        if Payment.objects.filter(provider=claim.provider, provider_txn_id__iexact=claim.txn_id).exists():
            return Response({"detail": "This transaction was already used"}, status=400)
        ingest_payment(claim.provider, claim.txn_id, claim.amount, payer_name=claim.customer.full_name,
                       reference=claim.customer.account_number, raw={"verified_by": request.user.username})
        claim.refresh_from_db()
        if claim.status == "pending":  # ingest closes it; this is a safety net
            claim.status, claim.resolved_at, claim.note = "verified", timezone.now(), "Confirmed by finance"
            claim.save()
        audit("staff.claim_verified", claim.customer.account_number, {"txn": claim.txn_id, "amount": str(claim.amount)},
              actor=request.user)
        return Response({"status": "verified"})
    reason = str(request.data.get("reason", "")).strip()[:200] or "We couldn't find this transaction"
    claim.status, claim.resolved_at, claim.note = "rejected", timezone.now(), reason
    claim.save()
    notify(claim.customer, "claim_rejected", f"We couldn't confirm bank transaction {claim.txn_id}: {reason}. "
                                             "Reply or open Help in the Zynet app if you think this is wrong.")
    audit("staff.claim_rejected", claim.customer.account_number, {"txn": claim.txn_id, "reason": reason}, actor=request.user)
    return Response({"status": "rejected"})


# ---------- Messages to customers ----------

def _audience(key):
    now = timezone.now()
    qs = Customer.objects.filter(user__is_active=True)
    if key == "active":
        qs = qs.filter(subscription__status__in=["active", "grace"])
    elif key == "expired":
        qs = qs.filter(subscription__status="expired")
    elif key == "due_soon":
        qs = qs.filter(subscription__status="active", subscription__expires_at__lte=now + timedelta(days=3))
    elif key.startswith("site:"):
        qs = qs.filter(site_id=key[5:] or 0)
    elif key.startswith("plan:"):
        qs = qs.filter(subscription__plan__code=key[5:])
    elif key != "all":
        return Customer.objects.none()
    return qs


@api_view(["GET", "POST"])
@permission_classes([Support])
def broadcast(request):
    """GET ?audience= returns how many people it reaches. POST {audience, message} sends it (SMS + their channels)."""
    key = str(request.query_params.get("audience") or request.data.get("audience") or "all")
    qs = _audience(key)
    if request.method == "GET":
        return Response({"count": qs.count()})
    text = str(request.data.get("message", "")).strip()
    if not 5 <= len(text) <= 480:
        return Response({"detail": "Write a message of 5 to 480 characters"}, status=400)
    batch = uuid.uuid4().hex[:10]
    n = 0
    for c in qs.iterator():
        notify(c, "broadcast", text, dedupe_key=f"bc:{batch}:{c.pk}")
        n += 1
    audit("staff.broadcast", key, {"count": n, "text": text[:120]}, actor=request.user)
    return Response({"sent": n})


@api_view(["POST"])
@permission_classes([Support])
def customer_message(request, customer_id):
    c = Customer.objects.filter(pk=customer_id).first()
    text = str(request.data.get("message", "")).strip()
    if not c or not 2 <= len(text) <= 480:
        return Response({"detail": "Write a message (up to 480 characters)"}, status=400)
    notify(c, "staff_message", text, dedupe_key=f"msg:{uuid.uuid4().hex[:12]}")
    audit("staff.message", c.account_number, {"text": text[:120]}, actor=request.user)
    return Response({"sent": True})


@api_view(["POST"])
@permission_classes([Support])
def customer_change_plan(request, customer_id):
    """Move a customer to another plan now. Time already paid is kept; the new speed applies immediately."""
    from apps.billing.services import get_or_create_subscription, sync_radius
    from apps.plans.models import Plan

    c = Customer.objects.filter(pk=customer_id).first()
    plan = Plan.objects.filter(code=request.data.get("plan", ""), is_hotspot=False, is_active=True).first()
    if not c or not plan:
        return Response({"detail": "Choose a home plan"}, status=400)
    sub = get_or_create_subscription(c, plan)
    old = sub.plan.name
    sub.plan, sub.scheduled_plan = plan, None
    sub.save(update_fields=["plan", "scheduled_plan", "updated_at"])
    if sub.status in ("active", "grace"):
        sync_radius(sub)
    notify(c, "plan_changed", f"Your Zynet plan is now {plan.name} ({plan.download_mbps} Mbps). Asante!")
    audit("staff.plan_changed", c.account_number, {"from": old, "to": plan.code}, actor=request.user)
    return Response({"plan": plan.name, "status": sub.status})


@api_view(["GET"])
@permission_classes([Staff])
def customer_extra(request, customer_id):
    """Usage for the last 30 days, recent messages and whether they're online right now."""
    from apps.network.models import LiveSession, UsageRecord

    c = Customer.objects.filter(pk=customer_id).first()
    if not c:
        return Response(status=404)
    since = timezone.localdate() - timedelta(days=29)
    usage = {u.date: u for u in UsageRecord.objects.filter(customer=c, date__gte=since)}
    days = []
    for i in range(30):
        d = since + timedelta(days=i)
        u = usage.get(d)
        days.append({"date": d, "down_gb": round((u.download_mb if u else 0) / 1024, 2), "up_gb": round((u.upload_mb if u else 0) / 1024, 2)})
    s = LiveSession.objects.filter(customer=c).order_by("-updated_at").first()
    online = bool(s and s.updated_at >= timezone.now() - timedelta(minutes=10))
    link = getattr(c, "link", None)
    return Response({
        "link": link and {"status": link.status, "label": link.get_status_display(), "since": link.status_since,
                          "last_seen": link.last_seen, "signal_dbm": link.signal_dbm, "ccq": link.ccq_percent,
                          "reconnects_24h": len([t for t in link.reconnects if t >= (timezone.now() - timedelta(hours=24)).isoformat()])},
        "usage": days, "total_gb": round(sum(d["down_gb"] + d["up_gb"] for d in days), 1),
        "online": online, "live": online and {"ip": s.ip_address, "down_mbps": round(s.rate_down_kbps / 1000, 1),
                                               "up_mbps": round(s.rate_up_kbps / 1000, 1), "since": s.started_at},
        "messages": [{"at": n.created_at, "kind": n.kind, "channel": n.channel, "status": n.status, "body": n.body}
                     for n in c.notifications.all()[:25]],
        "claims": [{"txn_id": x.txn_id, "amount": x.amount, "status": x.status, "at": x.created_at} for x in c.payment_claims.all()[:10]],
    })


# ---------- Hotspot codes ----------

@api_view(["GET", "POST"])
@permission_classes([Support])
def vouchers(request):
    """GET ?q= (last 4 characters or buyer phone) & status=. POST {id, action: revoke | unlock} to stop a code or free its device lock."""
    from apps.network.radius import backend as radius

    if request.method == "POST":
        v = Voucher.objects.filter(pk=request.data.get("id")).first()
        if not v:
            return Response(status=404)
        if request.data.get("action") == "unlock":
            v.mac_address = ""
            v.save(update_fields=["mac_address"])
            audit("staff.voucher_unlocked", f"voucher:{v.pk}", actor=request.user)
            return Response({"status": v.status, "mac": ""})
        v.status = Voucher.Status.REVOKED
        v.save(update_fields=["status"])
        audit("staff.voucher_revoked", f"voucher:{v.pk}", actor=request.user)
        return Response({"status": v.status})
    q = str(request.query_params.get("q", "")).strip().upper()
    qs = Voucher.objects.select_related("plan")
    if q:
        from apps.customers.models import normalize_phone

        phone = normalize_phone(q)
        qs = qs.filter(Q(code_hint=q[-4:]) | (Q(buyer_phone=phone) if phone else Q(pk=None)))
    if request.query_params.get("status"):
        qs = qs.filter(status=request.query_params["status"])
    now = timezone.now()
    today = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    return Response({
        "summary": {"active": Voucher.objects.filter(status="active").count(),
                    "sold_today": Voucher.objects.filter(created_at__gte=today).count(),
                    "unused": Voucher.objects.filter(status="unused").count()},
        "vouchers": [{"id": v.pk, "hint": v.code_hint, "plan": v.plan.name, "status": v.status, "phone": v.buyer_phone,
                      "via": v.sold_via, "mac": v.mac_address, "used_mb": v.used_mb, "limit_mb": v.data_limit_mb,
                      "created_at": v.created_at, "expires_at": v.expires_at,
                      "expired": bool(v.expires_at and v.expires_at <= now)} for v in qs.order_by("-created_at")[:200]],
    })


# ---------- Reports (CSV) ----------

def _csv(name, header, rows):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(header)
    for r in rows:
        w.writerow(r)
    resp = HttpResponse(out.getvalue(), content_type="text/csv")
    resp["Content-Disposition"] = f'attachment; filename="zynet-{name}-{timezone.localdate()}.csv"'
    return resp


@api_view(["GET"])
@permission_classes([Finance])
def report(request, kind):
    try:
        days = max(1, min(int(request.query_params.get("days", 30)), 366))
    except ValueError:
        days = 30
    since = timezone.now() - timedelta(days=days)
    audit("staff.report", kind, {"days": days}, actor=request.user)
    if kind == "payments":
        qs = Payment.objects.filter(received_at__gte=since).select_related("customer").order_by("-received_at")
        return _csv("payments", ["date", "channel", "transaction", "amount", "payer", "reference", "status", "customer", "matched_by"],
                    ([timezone.localtime(p.received_at).strftime("%Y-%m-%d %H:%M"), p.provider, p.provider_txn_id, p.amount,
                      p.payer_name or p.payer_phone, p.reference, p.status, p.customer and p.customer.account_number, p.match_method]
                     for p in qs.iterator()))
    if kind == "customers":
        qs = Customer.objects.select_related("subscription__plan", "site").order_by("account_number")
        return _csv("customers", ["account", "name", "phone", "email", "site", "plan", "status", "paid_until", "wallet", "joined"],
                    ([c.account_number, c.full_name, c.phone, c.email, c.site and c.site.name,
                      getattr(getattr(c, "subscription", None), "plan", None) and c.subscription.plan.name,
                      getattr(getattr(c, "subscription", None), "status", "none"),
                      getattr(getattr(c, "subscription", None), "expires_at", None) and timezone.localtime(c.subscription.expires_at).strftime("%Y-%m-%d"),
                      c.wallet_balance, c.created_at.date()] for c in qs.iterator()))
    if kind == "agent-sales":
        from apps.agents.models import AgentSale

        qs = AgentSale.objects.filter(at__gte=since).select_related("agent").order_by("-at")
        return _csv("agent-sales", ["date", "agent", "type", "amount", "commission", "reference"],
                    ([timezone.localtime(s.at).strftime("%Y-%m-%d %H:%M"), s.agent.business_name, s.kind, s.amount, s.commission, s.reference]
                     for s in qs.iterator()))
    if kind == "vouchers":
        qs = Voucher.objects.filter(created_at__gte=since).select_related("plan").order_by("-created_at")
        return _csv("hotspot-sales", ["date", "package", "price", "sold_via", "status", "used_mb", "code_ends"],
                    ([timezone.localtime(v.created_at).strftime("%Y-%m-%d %H:%M"), v.plan.name, v.plan.price, v.sold_via, v.status,
                      v.used_mb, v.code_hint] for v in qs.iterator()))
    return Response(status=404)


# ---------- Search everything ----------

@api_view(["GET"])
@permission_classes([Staff])
def search(request):
    q = str(request.query_params.get("q", "")).strip()
    if len(q) < 2:
        return Response({"results": []})
    res = []
    for c in Customer.objects.filter(Q(account_number__icontains=q) | Q(full_name__icontains=q) | Q(phone__icontains=q))[:8]:
        res.append({"type": "Customer", "label": f"{c.full_name} ({c.account_number})", "href": f"/admin/customers/{c.pk}"})
    for p in Payment.objects.filter(Q(provider_txn_id__icontains=q) | Q(reference__icontains=q)).select_related("customer")[:5]:
        res.append({"type": "Payment", "label": f"{p.provider_txn_id}: KSh {p.amount:,.0f}", "href": f"/admin/payments?q={p.provider_txn_id}"})
    if q.isdigit():
        for t in Ticket.objects.filter(pk=int(q))[:1]:
            res.append({"type": "Ticket", "label": f"#{t.pk} {t.category} ({t.status})", "href": "/admin/tickets"})
    if len(q) == 4:
        for v in Voucher.objects.filter(code_hint=q.upper())[:3]:
            res.append({"type": "Wi-Fi code", "label": f"...{v.code_hint} {v.plan.name} ({v.status})", "href": f"/admin/wifi?q={v.code_hint}"})
    return Response({"results": res})



# ---------- Customer routers ----------

@api_view(["GET", "POST"])
@permission_classes([Staff])
def routers(request):
    """GET: every paying customer's connection health. POST: check everyone now instead of waiting for the next run."""
    from apps.network.health import check_customer_links, links_snapshot

    if request.method == "POST":
        check_customer_links()
    return Response(links_snapshot(request.query_params.get("status") or None, request.query_params.get("site") or None,
                                   str(request.query_params.get("q", "")).strip()))


# ---------- Router setup (ready-to-import MikroTik configs) ----------

@api_view(["GET"])
@permission_classes([Admin])
def router_setup(request):
    from apps.network.models import Site
    from apps.network.routerconfig import ROLES, public_url, readiness

    default_role = {"core": "core", "tower": "tower", "hotspot": "ap"}
    return Response({"public_url": public_url(), "roles": ROLES, "sites": [{
        "id": s.pk, "name": s.name, "kind": s.kind, "default_role": default_role.get(s.kind, "tower"),
        "readiness": {r: readiness(s, r) for r in ROLES}, "online": s.is_online, "last_seen": s.last_seen,
    } for s in Site.objects.order_by("kind", "name")]})


@api_view(["GET"])
@permission_classes([Admin])
def router_config(request, site_id):
    from apps.network.models import Site
    from apps.network.routerconfig import build, server_peer

    site = Site.objects.filter(pk=site_id).first()
    if not site:
        return Response(status=404)
    if request.query_params.get("part") == "peer":
        return Response({"peer": server_peer(site)})
    try:
        name, text = build(site, request.query_params.get("role", "core"), request.query_params.get("uplink", "ether1"))
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=400)
    audit("staff.router_config", site.name, {"role": request.query_params.get("role")}, actor=request.user)
    resp = HttpResponse(text, content_type="text/plain; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{name}"'
    resp["Cache-Control"] = "no-store"
    return resp
