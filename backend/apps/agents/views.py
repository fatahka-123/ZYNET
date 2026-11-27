"""Agent app API: shops sell Wi-Fi vouchers, renew customers for cash and register new customers."""
import uuid
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from apps.accounts.models import User
from apps.customers.models import Customer, normalize_phone
from apps.hotspot.services import create_voucher
from apps.notifications.services import _sms_backend
from apps.payments.matching import ingest_payment
from apps.plans.models import Plan

from .models import Agent, AgentSale

KIND_LABEL = {"voucher": "Wi-Fi sale", "renewal": "Renewal", "registration": "New customer", "float_topup": "Float top-up"}


class IsAgent(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and hasattr(u, "agent") and u.agent.is_active)


def _totals(qs):
    sales = qs.exclude(kind="float_topup")
    t = sales.aggregate(n=Count("id"), amount=Sum("amount"), commission=Sum("commission"))
    return {"count": t["n"] or 0, "amount": t["amount"] or 0, "commission": t["commission"] or 0}


def agent_json(a):
    now = timezone.localtime()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return {"business_name": a.business_name, "float_balance": a.float_balance, "commission_earned": a.commission_earned,
            "commission_percent": a.commission_percent, "location": a.location, "phone": a.user.phone,
            "today": _totals(a.sales.filter(at__gte=today)),
            "week": _totals(a.sales.filter(at__gte=today - timedelta(days=today.weekday()))),
            "low_float": a.float_balance < 500,
            "due_soon": _my_customers(a).filter(subscription__expires_at__lte=now + timedelta(days=3)).count(),
            "recent_sales": [{"kind": s.kind, "amount": s.amount, "commission": s.commission, "reference": s.reference, "at": s.at}
                             for s in a.sales.all()[:20]]}


@api_view(["GET"])
@permission_classes([IsAgent])
def me(request):
    return Response(agent_json(request.user.agent))


@api_view(["POST"])
@permission_classes([IsAgent])
def sell_voucher(request):
    plan = Plan.objects.filter(code=request.data.get("plan", ""), is_hotspot=True, is_active=True).first()
    if not plan:
        return Response({"detail": "Choose a Wi-Fi package"}, status=400)
    agent = request.user.agent
    try:
        sale = agent.charge(plan.price, "voucher")
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=400)
    phone = normalize_phone(request.data.get("buyer_phone", ""))
    voucher, code = create_voucher(plan, buyer_phone=phone or "", sold_via="agent")
    sale.reference = f"voucher:{voucher.pk}"
    sale.save(update_fields=["reference"])
    if phone:
        _sms_backend().send(phone, f"Your Zynet Wi-Fi code: {code} ({plan.name}). One device only, can't be shared.")
    return Response({"code": code, "plan": plan.name, "commission": sale.commission, "float_balance": agent.float_balance})


@api_view(["POST"])
@permission_classes([IsAgent])
def renew_customer(request):
    """Customer pays the agent cash; their Zynet wallet is credited and the plan activates automatically."""
    customer = Customer.objects.filter(account_number__iexact=request.data.get("account_number", "")).first()
    try:
        amount = int(request.data.get("amount", 0))
    except (TypeError, ValueError):
        amount = 0
    if not customer or amount < 10:
        return Response({"detail": "Check the account number and amount"}, status=400)
    agent = request.user.agent
    try:
        sale = agent.charge(amount, "renewal", customer.account_number)
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=400)
    payment, _ = ingest_payment("agent", f"AG{agent.pk}-{uuid.uuid4().hex[:10]}", amount,
                                payer_name=agent.business_name, reference=customer.account_number)
    return Response({"customer": customer.full_name, "status": payment.status, "commission": sale.commission,
                     "float_balance": agent.float_balance})


@api_view(["POST"])
@permission_classes([IsAgent])
def register_customer(request):
    phone = normalize_phone(request.data.get("phone", ""))
    name = str(request.data.get("full_name", "")).strip()[:120]
    if not phone or not name:
        return Response({"detail": "Name and a valid phone are required"}, status=400)
    if User.objects.filter(phone=phone).exists():
        return Response({"detail": "Already registered"}, status=400)
    user = User.objects.create_user(username=phone, phone=phone)
    user.set_unusable_password()  # the customer sets their own password with an SMS code
    user.save()
    c = Customer.objects.create(user=user, full_name=name, phone=phone,
                                installation_address=str(request.data.get("address", ""))[:255])
    _sms_backend().send(phone, f"Karibu Zynet, {name.split()[0]}! Your account is {c.account_number}. "
                               "Open zynet.co.ke/customer to set your password and choose a plan.")
    from apps.audit.models import audit

    audit("agent.registered_customer", c.account_number, {"agent": request.user.agent.business_name}, actor=request.user)
    AgentSale.objects.create(agent=request.user.agent, kind="registration", amount=0, reference=c.account_number)
    return Response({"account_number": c.account_number}, status=201)


def _my_customers(agent):
    """Customers this agent signed up or has renewed: their own little book of business."""
    accounts = agent.sales.filter(kind__in=["registration", "renewal"]).values_list("reference", flat=True)
    return Customer.objects.filter(account_number__in=set(accounts), user__is_active=True).select_related("subscription__plan")


def _customer_card(c):
    sub = getattr(c, "subscription", None)
    plan = sub.plan if sub else None
    return {"name": c.full_name, "account_number": c.account_number, "phone": c.phone,
            "plan": plan and plan.name, "price": plan and plan.price, "status": sub.status if sub else "pending",
            "expires_at": sub and sub.expires_at, "wallet": c.wallet_balance}


@api_view(["GET"])
@permission_classes([IsAgent])
def lookup(request):
    """Find a home customer by account number or phone before taking their cash."""
    q = str(request.query_params.get("q", "")).strip()
    if len(q) < 4:
        return Response({"detail": "Type the account number or phone"}, status=400)
    phone = normalize_phone(q)
    c = Customer.objects.select_related("subscription__plan", "user").filter(
        Q(account_number__iexact=q) | (Q(phone=phone) if phone else Q(pk=None))).first()
    if not c or not c.user.is_active:
        return Response({"detail": "No customer found with that account number or phone"}, status=404)
    card = _customer_card(c)
    card["phone"] = c.phone[:-6] + "***" + c.phone[-3:]  # agents see enough to confirm, not the full number
    return Response(card)


@api_view(["GET"])
@permission_classes([IsAgent])
def customers(request):
    now = timezone.now()
    rows = [_customer_card(c) for c in _my_customers(request.user.agent)]
    for r in rows:
        r["due_soon"] = bool(r["expires_at"] and r["expires_at"] <= now + timedelta(days=3))
    rows.sort(key=lambda r: (not r["due_soon"], r["expires_at"] or now + timedelta(days=999)))
    return Response(rows)


@api_view(["GET"])
@permission_classes([IsAgent])
def sales(request):
    """Statement: totals, commission per day and every sale for the chosen period."""
    agent = request.user.agent
    try:
        days = max(1, min(int(request.query_params.get("days", 30)), 365))
    except ValueError:
        days = 30
    start = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days - 1)
    qs = agent.sales.filter(at__gte=start)
    by_day = {r["d"]: r for r in qs.exclude(kind="float_topup").annotate(d=TruncDate("at")).values("d")
              .annotate(amount=Sum("amount"), commission=Sum("commission"), n=Count("id"))}
    daily = []
    for i in range(days):
        d = (start + timedelta(days=i)).date()
        r = by_day.get(d, {})
        daily.append({"date": d, "amount": r.get("amount") or 0, "commission": r.get("commission") or 0, "count": r.get("n") or 0})
    by_kind = {r["kind"]: {"count": r["n"], "amount": r["amount"], "commission": r["c"]}
               for r in qs.values("kind").annotate(n=Count("id"), amount=Sum("amount"), c=Sum("commission"))}
    return Response({"days": days, "totals": _totals(qs), "by_kind": by_kind, "daily": daily,
                     "float_added": qs.filter(kind="float_topup").aggregate(s=Sum("amount"))["s"] or 0,
                     "sales": [{"kind": s.kind, "label": KIND_LABEL.get(s.kind, s.kind), "amount": s.amount,
                                "commission": s.commission, "reference": s.reference, "at": s.at} for s in qs[:300]]})


@api_view(["POST", "GET"])
@permission_classes([IsAgent])
def float_topup(request):
    """POST {amount, phone?}: M-Pesa prompt on the agent's phone; float is credited the moment it's paid.
    GET ?ref=: check whether it's been paid."""
    from apps.payments.models import PaymentRequest
    from apps.payments.services import start_agent_float

    agent = request.user.agent
    if request.method == "GET":
        req = PaymentRequest.objects.filter(reference=request.query_params.get("ref"), agent=agent).first()
        if not req:
            return Response(status=404)
        agent.refresh_from_db()
        return Response({"status": req.status, "float_balance": agent.float_balance})
    try:
        amount = int(request.data.get("amount", 0))
    except (TypeError, ValueError):
        amount = 0
    if amount < 100 or amount > 150000:
        return Response({"detail": "Top up between KSh 100 and KSh 150,000"}, status=400)
    phone = normalize_phone(request.data.get("phone", "")) or agent.user.phone
    if not phone:
        return Response({"detail": "Enter the M-Pesa number to charge"}, status=400)
    req = start_agent_float(agent, amount, phone)
    if req.status == PaymentRequest.Status.FAILED:
        from apps.payments.services import failure_message

        return Response({"detail": failure_message(req, f"FLOAT{agent.pk}")}, status=503 if req.result.get("error") == "not_configured" else 502)
    return Response({"reference": str(req.reference), "status": req.status}, status=202)
