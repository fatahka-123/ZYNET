"""Agent app API: shops sell Wi-Fi vouchers, renew customers for cash and register new customers."""
import uuid

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from apps.accounts.models import User
from apps.customers.models import Customer, normalize_phone
from apps.hotspot.services import create_voucher
from apps.notifications.services import _sms_backend
from apps.payments.matching import ingest_payment
from apps.plans.models import Plan

from .models import Agent


class IsAgent(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and hasattr(u, "agent") and u.agent.is_active)


def agent_json(a):
    return {"business_name": a.business_name, "float_balance": a.float_balance, "commission_earned": a.commission_earned,
            "commission_percent": a.commission_percent,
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
                               "Open zynet.co.ke/app to set your password and choose a plan.")
    from apps.audit.models import audit

    audit("agent.registered_customer", c.account_number, {"agent": request.user.agent.business_name}, actor=request.user)
    return Response({"account_number": c.account_number}, status=201)
