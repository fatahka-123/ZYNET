"""Customer app features beyond the basics: doctor, status, coverage, usage, receipts, pay-for-someone,
borrow-a-day, pause, referrals, AI chat, privacy, installation booking, Wi-Fi and push."""
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.accounts.permissions import IsCustomer
from apps.assistant.engine import reply as assistant_reply
from apps.assistant.models import Message
from apps.audit.models import audit
from apps.billing import services as billing
from apps.network import services as net
from apps.network.models import Site
from apps.notifications.models import PushSubscription
from apps.operations.models import Device, InstallationJob, WifiChangeRequest
from apps.payments.models import Payment
from apps.payments.services import start_customer_payment
from apps.plans.models import Plan
from apps.support.models import Ticket, TicketMessage

from .models import Customer, normalize_phone


@api_view(["POST"])
@permission_classes([IsCustomer])
def doctor(request):
    return Response(net.diagnose(request.user.customer))


@api_view(["GET"])
@permission_classes([AllowAny])
def status_page(request):
    return Response(net.public_status())


@api_view(["GET"])
@permission_classes([AllowAny])
@throttle_classes([ScopedRateThrottle])
def coverage(request):
    try:
        lat, lng = float(request.query_params["lat"]), float(request.query_params["lng"])
    except (KeyError, ValueError):
        return Response({"detail": "lat and lng are required"}, status=400)
    if not (-5 <= lat <= 5.5 and 33.5 <= lng <= 42.5):
        return Response({"covered": False, "message": "That location is outside Kenya."})
    return Response(net.coverage_check(lat, lng))


coverage.cls.throttle_scope = "voucher"


@api_view(["GET"])
@permission_classes([AllowAny])
def hotspots(request):
    return Response([{"name": s.name, "lat": s.latitude, "lng": s.longitude, "online": s.is_online}
                     for s in Site.objects.filter(kind="hotspot", is_public=True)])


@api_view(["GET"])
@permission_classes([IsCustomer])
def usage(request):
    since = timezone.localdate() - timedelta(days=30)
    rows = request.user.customer.usage.filter(date__gte=since)
    return Response([{"date": r.date, "download_mb": r.download_mb, "upload_mb": r.upload_mb, "peak_hour": r.peak_hour} for r in rows])


@api_view(["GET"])
@permission_classes([IsCustomer])
def history(request):
    c = request.user.customer
    return Response({
        "payments": [{"id": p.pk, "date": p.received_at, "amount": p.amount, "channel": p.get_provider_display(),
                      "reference": p.provider_txn_id, "status": p.status} for p in c.payments.all()[:100]],
        "wallet": [{"date": e.created_at, "amount": e.amount, "kind": e.get_kind_display(), "reference": e.reference,
                    "balance_after": e.balance_after} for e in c.wallet_entries.all()[:100]],
    })


@api_view(["GET"])
@permission_classes([IsCustomer])
def receipt(request, payment_id):
    c = request.user.customer
    p = Payment.objects.filter(pk=payment_id, customer=c).first()
    if not p:
        return Response(status=404)
    return Response({
        "receipt_number": f"ZYN-{p.pk:06d}", "date": p.received_at, "customer": c.full_name,
        "account_number": c.account_number, "amount": p.amount, "channel": p.get_provider_display(),
        "provider_reference": p.provider_txn_id, "issued_by": "Zynet", "tagline": "Beyond Connection",
    })


@api_view(["GET"])
@permission_classes([AllowAny])
@throttle_classes([ScopedRateThrottle])
def account_lookup(request):
    """For 'pay for someone': confirms the account by showing a masked name only."""
    c = Customer.objects.filter(account_number__iexact=request.query_params.get("account", "")).first()
    if not c:
        return Response({"found": False}, status=404)
    first = c.full_name.split()[0]
    return Response({"found": True, "name": first[0] + "*" * (len(first) - 2) + first[-1] if len(first) > 2 else first})


account_lookup.cls.throttle_scope = "voucher"


class PayForInput(serializers.Serializer):
    account_number = serializers.CharField(max_length=20)
    phone = serializers.CharField(max_length=15)
    amount = serializers.DecimalField(max_digits=10, decimal_places=0, min_value=10, max_value=150000)


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([ScopedRateThrottle])
def pay_for(request):
    """Family, friends, roommates or diaspora pay into anyone's account. Shares add up; the plan
    switches on automatically once the wallet covers it (that's split billing too)."""
    d = PayForInput(data=request.data)
    d.is_valid(raise_exception=True)
    v = d.validated_data
    target = Customer.objects.filter(account_number__iexact=v["account_number"]).first()
    phone = normalize_phone(v["phone"])
    if not target or not phone:
        return Response({"detail": "Check the account number and phone"}, status=400)
    outcome, req = start_customer_payment(target, "topup", phone=phone, topup_amount=v["amount"])
    if outcome == "failed":
        from apps.payments.services import failure_message

        return Response({"detail": failure_message(req)}, status=503 if req.result.get("error") == "not_configured" else 502)
    return Response({"outcome": outcome, "amount": req.amount}, status=202)


pay_for.cls.throttle_scope = "payment"


@api_view(["GET", "POST"])
@permission_classes([IsCustomer])
def borrow(request):
    c = request.user.customer
    if request.method == "GET":
        return Response(billing.loan_eligibility(c))
    try:
        loan = billing.borrow_a_day(c)
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=400)
    return Response({"amount": loan.amount, "hours": loan.hours})


def _pause_json(r):
    return r and {"id": r.pk, "days": r.days, "start_date": r.start_date, "status": r.status,
                  "status_label": r.get_status_display(), "staff_note": r.staff_note, "created_at": r.created_at}


@api_view(["GET", "POST"])
@permission_classes([IsCustomer])
def pause(request):
    """Customers request a pause; an admin approves it (see staff pause requests)."""
    c = request.user.customer
    if request.method == "GET":
        return Response({"request": _pause_json(c.pause_requests.first())})
    from datetime import date as _date

    try:
        start = _date.fromisoformat(str(request.data.get("start_date") or timezone.localdate()))
        req = billing.request_pause(c, int(request.data.get("days", 0)), start, str(request.data.get("reason", "")))
    except (ValueError, TypeError) as exc:
        return Response({"detail": str(exc)}, status=400)
    return Response({"request": _pause_json(req)}, status=201)


@api_view(["POST"])
@permission_classes([IsCustomer])
def resume(request):
    try:
        sub = billing.resume_subscription(request.user.customer)
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=400)
    return Response({"expires_at": sub.expires_at})


@api_view(["GET"])
@permission_classes([IsCustomer])
def referrals(request):
    c = request.user.customer
    invited = Customer.objects.filter(referred_by=c)
    earned = sum((e.amount for e in c.wallet_entries.filter(kind="referral") if e.reference.startswith("referred:")), Decimal(0))
    return Response({
        "code": c.referral_code,
        "link": f"https://zynet.co.ke/join?ref={c.referral_code}",
        "reward_per_friend": __import__("apps.staff.config", fromlist=["cfg"]).cfg().referral_reward,
        "friend_gets": __import__("apps.staff.config", fromlist=["cfg"]).cfg().welcome_reward,
        "friends_joined": invited.count(), "earned": earned,
        "friends": [{"name": f.full_name.split()[0], "joined": f.created_at,
                     "rewarded": c.wallet_entries.filter(reference=f"referred:{f.account_number}").exists()} for f in invited[:50]],
    })


@api_view(["GET", "POST"])
@permission_classes([IsCustomer])
@throttle_classes([ScopedRateThrottle])
def assistant(request):
    c = request.user.customer
    if request.method == "GET":
        msgs = Message.objects.filter(conversation__customer=c, conversation__channel="app").order_by("-at")[:30]
        return Response([{"role": m.role, "content": m.content, "actions": m.actions, "at": m.at} for m in reversed(msgs)])
    text = str(request.data.get("message", "")).strip()
    if not text:
        return Response({"detail": "Type a message"}, status=400)
    return Response(assistant_reply(c, text))


assistant.cls.throttle_scope = "assistant"


@api_view(["GET"])
@permission_classes([IsCustomer])
def privacy_export(request):
    """Data Protection Act: customers can download everything Zynet holds about them."""
    c = request.user.customer
    audit("privacy.export", c.account_number, actor=request.user)
    from .views import me_json

    return Response({
        "profile": me_json(c),
        "address": c.installation_address, "created_at": c.created_at,
        "payments": list(c.payments.values("received_at", "amount", "provider", "provider_txn_id", "status")),
        "wallet": list(c.wallet_entries.values("created_at", "amount", "kind", "reference")),
        "tickets": list(c.tickets.values("created_at", "category", "description", "status")),
        "usage": list(c.usage.values("date", "download_mb", "upload_mb")),
        "notifications": list(c.notifications.values("created_at", "kind", "channel", "body")[:500]),
    })


@api_view(["POST"])
@permission_classes([IsCustomer])
def privacy_delete(request):
    c = request.user.customer
    c.deletion_requested_at = timezone.now()
    c.save(update_fields=["deletion_requested_at"])
    t = Ticket.objects.create(customer=c, category="other", priority="high",
                              description="Data deletion request (Data Protection Act). Close account and erase personal data "
                                          "after legally required financial records retention.")
    audit("privacy.delete_requested", c.account_number, actor=request.user)
    return Response({"ticket_id": t.pk, "detail": "Request received. We'll confirm within 30 days."})


class BookingInput(serializers.Serializer):
    plan = serializers.SlugRelatedField(slug_field="code", queryset=Plan.objects.filter(is_active=True, is_hotspot=False))
    address = serializers.CharField(max_length=255)
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6)
    preferred_date = serializers.DateField()


@api_view(["POST"])
@permission_classes([IsCustomer])
def book_installation(request):
    d = BookingInput(data=request.data)
    d.is_valid(raise_exception=True)
    v = d.validated_data
    if v["preferred_date"] < timezone.localdate():
        return Response({"detail": "Choose a future date"}, status=400)
    c = request.user.customer
    cov = net.coverage_check(v["latitude"], v["longitude"])
    site = Site.objects.filter(name=cov.get("nearest_site")).first() if cov["covered"] else None
    with transaction.atomic():
        c.installation_address, c.latitude, c.longitude, c.preferred_plan = v["address"], v["latitude"], v["longitude"], v["plan"]
        c.save()
        billing.get_or_create_subscription(c, v["plan"])
        job = InstallationJob.objects.create(
            customer=c, kind="install" if cov["covered"] else "survey", plan=v["plan"], site=site,
            address=v["address"], latitude=v["latitude"], longitude=v["longitude"],
            scheduled_for=timezone.make_aware(timezone.datetime.combine(v["preferred_date"], timezone.datetime.min.time())) + timedelta(hours=9))
    audit("job.booked", f"job:{job.pk}", {"customer": c.account_number})
    from apps.operations.services import auto_assign

    auto_assign(job)
    return Response({"job_id": job.pk, "kind": job.kind, "coverage": cov}, status=201)


@api_view(["GET", "POST"])
@permission_classes([IsCustomer])
def ticket_messages(request, ticket_id):
    t = Ticket.objects.filter(pk=ticket_id, customer=request.user.customer).first()
    if not t:
        return Response(status=404)
    if request.method == "POST":
        body = str(request.data.get("body", "")).strip()[:4000]
        if not body:
            return Response({"detail": "Empty message"}, status=400)
        TicketMessage.objects.create(ticket=t, author=request.user, body=body)
        if t.status == "waiting":
            t.status = "open"
            t.save(update_fields=["status", "updated_at"])
    return Response({"status": t.status, "ai_summary": t.ai_summary, "messages": [
        {"from": "you" if m.author_id == request.user.pk else ("Zyra (AI)" if m.from_ai else "Zynet support"),
         "body": m.body, "at": m.at} for m in t.messages.order_by("at")]})


class WifiInput(serializers.Serializer):
    ssid = serializers.RegexField(r"^[\w\- ]{1,32}$", required=False)
    password = serializers.CharField(min_length=8, max_length=63, required=False, write_only=True)
    guest_enabled = serializers.BooleanField(required=False)


@api_view(["GET", "POST"])
@permission_classes([IsCustomer])
def wifi(request):
    """Home Wi-Fi settings for Zynet-managed routers (applied by the ACS over TR-069)."""
    c = request.user.customer
    router = Device.objects.filter(customer=c, kind="router", is_managed=True).first()
    if not router:
        return Response({"managed": False, "detail": "Wi-Fi control is available with a Zynet-managed router. Ask support to upgrade."})
    if request.method == "GET":
        last = c.wifi_requests.order_by("-created_at").first()
        return Response({"managed": True, "router": router.model, "last_change": last and {"ssid": last.ssid, "status": last.status, "at": last.created_at}})
    d = WifiInput(data=request.data)
    d.is_valid(raise_exception=True)
    v = d.validated_data
    req = WifiChangeRequest.objects.create(customer=c, device=router, ssid=v.get("ssid", ""),
                                           password_set=bool(v.get("password")), guest_enabled=v.get("guest_enabled"))
    from apps.operations.acs import push_wifi_settings

    push_wifi_settings(req, v.get("password"))
    return Response({"status": req.status}, status=202)


@api_view(["POST"])
@permission_classes([IsCustomer])
def push_subscribe(request):
    try:
        sub = request.data["subscription"]
        PushSubscription.objects.update_or_create(
            endpoint=sub["endpoint"][:500],
            defaults={"customer": request.user.customer, "p256dh": sub["keys"]["p256dh"][:200], "auth": sub["keys"]["auth"][:100]})
    except (KeyError, TypeError):
        return Response({"detail": "Bad subscription"}, status=400)
    c = request.user.customer
    if "push" not in (c.reminder_channels or []):
        c.reminder_channels = list(set((c.reminder_channels or ["sms"]) + ["push"]))
        c.save(update_fields=["reminder_channels"])
    return Response({"ok": True})


@api_view(["POST"])
@permission_classes([IsCustomer])
def hotspot_roaming(request):
    """Home subscribers roam free on Zynet hotspots: one day-code per day while their plan is active."""
    from apps.billing.models import Subscription
    from apps.hotspot.models import Voucher
    from apps.hotspot.services import create_voucher
    from apps.notifications.services import _sms_backend

    c = request.user.customer
    if not Subscription.objects.filter(customer=c, status="active").exists():
        return Response({"detail": "Hotspot roaming is included while your home plan is active."}, status=400)
    if Voucher.objects.filter(buyer=c, sold_via="roaming", created_at__date=timezone.localdate()).exists():
        return Response({"detail": "Today's roaming code was already sent to you by SMS."}, status=409)
    daily = [p for p in Plan.objects.filter(is_hotspot=True, is_active=True).order_by("price") if p.hours >= 24]
    plan = daily[0] if daily else None
    if not plan:
        return Response({"detail": "Hotspot roaming isn't available yet."}, status=400)
    _, code = create_voucher(plan, buyer_phone=c.phone, buyer=c, sold_via="roaming")
    _sms_backend().send(c.phone, f"Your free Zynet hotspot code for today: {code}")
    return Response({"code": code, "valid_hours": plan.hours})


@api_view(["GET"])
@permission_classes([AllowAny])
@throttle_classes([ScopedRateThrottle])
def hotspot_session(request):
    """The Zynet Wi-Fi page shows the device's package: data left, time left, and a nudge to buy more."""
    from apps.hotspot.services import session_for_mac

    v = session_for_mac(request.query_params.get("mac", ""))
    if not v:
        return Response({"active": False})
    left_minutes = max(int((v.expires_at - timezone.now()).total_seconds() // 60), 0) if v.expires_at else None
    low = (v.data_limit_mb and v.used_mb >= v.data_limit_mb * 0.8) or (left_minutes is not None and left_minutes <= 15)
    return Response({
        "active": v.status == "active", "status": v.status, "package": v.plan.name, "speed_mbps": v.plan.download_mbps,
        "data_limit_mb": v.data_limit_mb, "used_mb": v.used_mb, "remaining_mb": v.remaining_mb,
        "expires_at": v.expires_at, "minutes_left": left_minutes, "running_low": bool(low),
    })


hotspot_session.cls.throttle_scope = "voucher"


@api_view(["GET"])
@permission_classes([AllowAny])
def public_settings(request):
    from apps.staff.config import cfg

    c = cfg()
    return Response({"brand_name": c.brand_name, "tagline": c.tagline, "support_phone": c.support_phone,
                     "support_email": c.support_email, "support_whatsapp": c.support_whatsapp,
                     "paybill_number": c.paybill_number, "hotspot_message": c.hotspot_message,
                     "max_pause_days": c.max_pause_days, "reminder_days_before": c.reminder_days_before})


@api_view(["GET"])
@permission_classes([AllowAny])
@throttle_classes([ScopedRateThrottle])
def hotspot_suggest(request):
    from apps.hotspot.services import suggest_package

    return Response(suggest_package(request.query_params.get("phone", "")) or {})


hotspot_suggest.cls.throttle_scope = "voucher"


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([ScopedRateThrottle])
def coverage_request(request):
    """'Bring Zynet here': register demand outside current coverage."""
    from apps.network.models import CoverageRequest

    phone = normalize_phone(request.data.get("phone", ""))
    try:
        lat, lng = float(request.data["lat"]), float(request.data["lng"])
    except (KeyError, TypeError, ValueError):
        return Response({"detail": "Location is required"}, status=400)
    name = str(request.data.get("name", "")).strip()[:120]
    if not phone or not name:
        return Response({"detail": "Your name and phone number are required"}, status=400)
    CoverageRequest.objects.create(name=name, phone=phone, area=str(request.data.get("area", ""))[:120],
                                   latitude=round(lat, 6), longitude=round(lng, 6),
                                   wants=request.data.get("wants") if request.data.get("wants") in ("home", "business", "hotspot") else "home")
    near = CoverageRequest.objects.filter(latitude__range=(lat - 0.01, lat + 0.01), longitude__range=(lng - 0.01, lng + 0.01)).count()
    if near in (10, 25, 50):
        from apps.staff.alerts import raise_alert

        raise_alert("coverage_demand", f"{near} people want Zynet near {request.data.get('area') or f'{lat:.3f}, {lng:.3f}'}", "info",
                    "Enough demand to consider a new tower or hotspot there.", "/admin/demand", f"demand:{round(lat, 2)}:{round(lng, 2)}:{near}")
    return Response({"ok": True, "people_nearby": near,
                     "message": f"Thanks! {near} {'person' if near == 1 else 'people'} near you {'wants' if near == 1 else 'want'} Zynet. We'll text you when we arrive."}, status=201)


coverage_request.cls.throttle_scope = "voucher"


# ---------- Sponsored Wi-Fi (public, on the Wi-Fi page) ----------

@api_view(["GET"])
@permission_classes([AllowAny])
def sponsored_offer(request):
    from django.db.models import F

    from apps.hotspot.models import Sponsorship
    from apps.hotspot.services import active_sponsorship

    site = Site.objects.filter(pk=request.query_params.get("site") or 0).first()
    sp = active_sponsorship(site)
    if not sp:
        return Response({})
    Sponsorship.objects.filter(pk=sp.pk).update(views=F("views") + 1)
    return Response({"id": sp.pk, "name": sp.name, "message": sp.message, "link": sp.link,
                     "package": sp.plan.name, "left": sp.max_claims - sp.claims})


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([ScopedRateThrottle])
def sponsored_claim(request):
    from apps.hotspot.services import claim_sponsored

    phone = normalize_phone(request.data.get("phone", ""))
    if not phone:
        return Response({"detail": "Enter a valid phone number. Your free code is sent there by SMS."}, status=400)
    try:
        claim_sponsored(int(request.data.get("id", 0)), phone)
    except (ValueError, TypeError) as exc:
        return Response({"detail": str(exc) or "Offer not found"}, status=400)
    return Response({"sent_to": phone[:5] + "****" + phone[-3:]})


sponsored_claim.cls.throttle_scope = "voucher"


# ---------- Equipment on instalments (customer) ----------

def equipment_json(ep):
    return {"id": ep.pk, "item": ep.item, "total": ep.total, "deposit": ep.deposit, "months": ep.months,
            "monthly": ep.monthly, "paid": ep.paid, "balance": ep.balance, "next_due": ep.next_due,
            "status": ep.status, "created_at": ep.created_at,
            "progress": int(ep.paid / ep.total * 100) if ep.total else 100}


@api_view(["GET"])
@permission_classes([IsCustomer])
def my_equipment(request):
    return Response([equipment_json(e) for e in request.user.customer.equipment_plans.order_by("-created_at")])


@api_view(["POST"])
@permission_classes([IsCustomer])
@throttle_classes([ScopedRateThrottle])
def equipment_pay(request, plan_id):
    from apps.payments.services import start_equipment_payment
    from apps.billing.models import EquipmentPlan

    c = request.user.customer
    from apps.billing.services import collect_instalments

    if c.equipment_plans.filter(pk=plan_id, status="active").exists() and collect_instalments(customer=c, force=True):
        return Response({"status": "done", "detail": "Paid from your wallet balance."})
    try:
        req = start_equipment_payment(c, plan_id, normalize_phone(request.data.get("phone", "")) or None)
    except EquipmentPlan.DoesNotExist:
        return Response(status=404)
    if req.status == "failed":
        from apps.payments.services import failure_message

        return Response({"detail": failure_message(req)}, status=503 if req.result.get("error") == "not_configured" else 502)
    return Response({"status": "pending", "reference": str(req.reference)}, status=202)


equipment_pay.cls.throttle_scope = "payment"
