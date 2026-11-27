"""Starting payments: works out what the customer owes and asks M-Pesa for it."""
from decimal import Decimal

from django.conf import settings
from django.db import transaction

from apps.audit.models import audit
from apps.billing.models import Subscription
from apps.billing.services import activate_from_wallet, apply_upgrade, get_or_create_subscription, upgrade_quote
from apps.customers.models import WalletEntry
from apps.hotspot.services import price_with_coupon, record_redemption

from .models import PaymentRequest
from .providers.mpesa import DarajaClient, DarajaError

MIN_STK_AMOUNT = Decimal("1")


def _send_stk(req, account_ref, description):
    try:
        req.checkout_id = DarajaClient().stk_push(req.phone, req.amount, account_ref, description)
    except (DarajaError, Exception) as exc:  # network errors included
        req.status, req.result = PaymentRequest.Status.FAILED, {"error": str(exc)[:200]}
    req.save()
    return req


def start_customer_payment(customer, purpose, plan=None, coupon_code="", phone=None, topup_amount=None):
    """
    Returns (outcome, payment_request_or_None):
      "done"    - wallet already covered it, applied immediately
      "pending" - STK Push sent; activation happens when M-Pesa confirms
      "failed"  - provider refused; nothing charged
    """
    phone = phone or customer.phone
    discount, coupon = Decimal(0), None

    if purpose == PaymentRequest.Purpose.UPGRADE:
        sub = Subscription.objects.get(customer=customer)
        quote = upgrade_quote(sub, plan)
        if not quote["allowed"]:
            raise ValueError(quote["reason"])
        owed = quote["amount_to_pay"] - customer.wallet_balance
        if owed <= 0:
            apply_upgrade(sub, plan)
            return "done", None
    elif purpose == PaymentRequest.Purpose.SUBSCRIPTION:
        price = plan.price
        if coupon_code:
            price, discount, coupon = price_with_coupon(coupon_code, plan, customer=customer)
        owed = price - customer.wallet_balance
        if owed <= 0:
            if coupon:
                customer.adjust_wallet(discount, WalletEntry.Kind.CREDIT, f"coupon:{coupon.code}")
                record_redemption(coupon, discount, customer=customer)
            get_or_create_subscription(customer, plan)
            activate_from_wallet(customer, plan)
            return "done", None
    elif purpose == PaymentRequest.Purpose.TOPUP:
        owed = Decimal(topup_amount)
    else:
        raise ValueError("Unsupported purpose")

    owed = max(owed, MIN_STK_AMOUNT).quantize(Decimal("1"))
    with transaction.atomic():
        req = PaymentRequest.objects.create(
            customer=customer, phone=phone, purpose=purpose, plan=plan,
            coupon=coupon, discount=discount, amount=owed,
        )
    audit("payment.requested", customer.account_number, {"purpose": purpose, "amount": str(owed)})
    from apps.staff.config import cfg

    _send_stk(req, customer.account_number, cfg().brand_name)
    return ("failed" if req.status == PaymentRequest.Status.FAILED else "pending"), req


def start_equipment_payment(customer, plan_id, phone=None):
    from apps.billing.models import EquipmentPlan

    ep = EquipmentPlan.objects.get(pk=plan_id, customer=customer, status=EquipmentPlan.Status.ACTIVE)
    amount = min(ep.monthly, ep.balance)
    req = PaymentRequest.objects.create(customer=customer, phone=phone or customer.phone,
                                        purpose=PaymentRequest.Purpose.EQUIPMENT, amount=max(amount, MIN_STK_AMOUNT))
    audit("payment.requested", customer.account_number, {"purpose": "equipment", "amount": str(req.amount)})
    _send_stk(req, customer.account_number, "Equipment")
    return req


def start_agent_float(agent, amount, phone):
    req = PaymentRequest.objects.create(phone=phone, purpose=PaymentRequest.Purpose.AGENT_FLOAT, agent=agent,
                                        amount=Decimal(amount).quantize(Decimal("1")))
    audit("agent.float_requested", agent.business_name, {"amount": str(req.amount)})
    _send_stk(req, f"FLOAT{agent.pk}", "Zynet float")
    return req


def start_hotspot_purchase(phone, plan, mac_address="", coupon_code="", recipient_phone="", auto_topup=False, renews_voucher=None):
    from apps.hotspot.services import hotspot_price

    if not plan.is_hotspot:
        raise ValueError("Not a hotspot package")
    price, discount, coupon = hotspot_price(plan), Decimal(0), None
    if coupon_code:
        price, discount, coupon = price_with_coupon(coupon_code, plan, phone=phone)
    req = PaymentRequest.objects.create(
        phone=phone, purpose=PaymentRequest.Purpose.HOTSPOT, plan=plan, amount=max(price, MIN_STK_AMOUNT),
        coupon=coupon, discount=discount, mac_address=mac_address, recipient_phone=recipient_phone or "",
        auto_topup=bool(auto_topup) and not recipient_phone, renews_voucher=renews_voucher,
    )
    _send_stk(req, settings.ISP["HOTSPOT_ACCOUNT"], "Wi-Fi")
    return req
