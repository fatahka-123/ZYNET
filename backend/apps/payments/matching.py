"""
The matching engine. Every channel's money ends up here; it finds the customer and puts the
money to work. Rules, in order:
  1. a payment request we created (STK / card checkout)
  2. the customer's account number in the reference ("ZN1042", "zn 1042", "ZN-1042")
  3. the paying phone (customer's own, or a phone learned from earlier payments)
  4. a bank payer name learned from earlier payments
  otherwise -> Unmatched queue for staff, who assign it once and the system learns.
"""
import logging
import re
from decimal import Decimal

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.models import audit
from apps.customers.models import Customer, PayerAlias, WalletEntry, normalize_phone
from apps.notifications.services import notify

from .models import Payment, PaymentRequest

log = logging.getLogger(__name__)


def _account_regex():
    prefix = re.escape(settings.ISP["ACCOUNT_PREFIX"])
    return re.compile(rf"(?<![A-Z0-9]){prefix}[\s\-_/]*(\d{{4,7}})(?!\d)", re.IGNORECASE)


def find_account_number(text):
    if not text:
        return None
    m = _account_regex().search(str(text))
    return f"{settings.ISP['ACCOUNT_PREFIX']}{m.group(1)}" if m else None


def is_hotspot_reference(text):
    return str(text or "").strip().upper() == settings.ISP["HOTSPOT_ACCOUNT"]


def identify_customer(payment):
    if payment.request_id and payment.request.customer_id:
        return payment.request.customer, "request"
    acct = find_account_number(payment.reference)
    if acct:
        c = Customer.objects.filter(account_number__iexact=acct).first()
        if c:
            return c, "account_number"
    phone = normalize_phone(payment.payer_phone)
    if phone:
        c = Customer.objects.filter(phone=phone).first()
        if c:
            return c, "phone"
        alias = PayerAlias.objects.filter(kind=PayerAlias.Kind.PHONE, value=phone).select_related("customer").first()
        if alias:
            return alias.customer, "learned_phone"
    if payment.payer_name:
        alias = PayerAlias.objects.filter(
            kind=PayerAlias.Kind.BANK_NAME, value=payment.payer_name.strip().upper()
        ).select_related("customer").first()
        if alias:
            return alias.customer, "learned_bank_name"
    return None, ""


def _learn(customer, payment):
    phone = normalize_phone(payment.payer_phone)
    if phone and phone != customer.phone:
        PayerAlias.objects.get_or_create(kind=PayerAlias.Kind.PHONE, value=phone, defaults={"customer": customer})
    if payment.provider == Payment.Provider.BANK and payment.payer_name:
        PayerAlias.objects.get_or_create(
            kind=PayerAlias.Kind.BANK_NAME, value=payment.payer_name.strip().upper(), defaults={"customer": customer}
        )


def ingest_payment(provider, txn_id, amount, payer_phone="", payer_name="", reference="", raw=None, request=None):
    """
    Record money exactly once, then process it. A repeated notification for the same
    provider transaction returns the existing row and changes nothing.
    """
    amount = Decimal(str(amount))
    if amount <= 0:
        raise ValueError("Amount must be positive")
    existing = Payment.objects.filter(provider=provider, provider_txn_id=txn_id).first()
    if existing:
        return existing, False
    try:
        with transaction.atomic():
            payment = Payment.objects.create(
                provider=provider,
                provider_txn_id=txn_id,
                amount=amount,
                payer_phone=normalize_phone(payer_phone) or (payer_phone or "")[:15],
                payer_name=(payer_name or "")[:120],
                reference=(reference or "")[:120],
                raw=raw or {},
                request=request,
            )
    except IntegrityError:  # two copies arrived at the same moment
        return Payment.objects.get(provider=provider, provider_txn_id=txn_id), False
    audit("payment.received", f"{provider}:{txn_id}", {"amount": str(amount), "ref": reference})
    process_payment(payment.pk)
    return Payment.objects.get(pk=payment.pk), True


@transaction.atomic
def process_payment(payment_id, assigned_customer=None, actor=None):
    payment = Payment.objects.select_for_update().select_related("request").get(pk=payment_id)
    if payment.status == Payment.Status.PROCESSED:
        return payment
    req = payment.request

    if (req and req.purpose == PaymentRequest.Purpose.HOTSPOT) or (
        not req and not assigned_customer and is_hotspot_reference(payment.reference)
    ):
        return _process_hotspot(payment, req)

    if assigned_customer:
        customer, method = assigned_customer, "manual"
    else:
        customer, method = identify_customer(payment)
    if customer is None:
        payment.status = Payment.Status.UNMATCHED
        payment.save(update_fields=["status"])
        audit("payment.unmatched", f"payment:{payment.pk}", {"amount": str(payment.amount), "ref": payment.reference})
        return payment

    payment.customer, payment.match_method = customer, method
    customer.adjust_wallet(payment.amount, WalletEntry.Kind.PAYMENT, f"{payment.provider}:{payment.provider_txn_id}")
    if method in ("account_number", "request", "manual"):
        _learn(customer, payment)

    from apps.billing.services import repay_open_loans, reward_referral_if_first_payment

    repay_open_loans(customer)
    _apply_purpose(customer, payment, req)

    payment.status, payment.processed_at = Payment.Status.PROCESSED, timezone.now()
    payment.save()
    if reward_referral_if_first_payment(customer):
        from apps.billing.services import activate_from_wallet

        activate_from_wallet(customer)
    if req:
        req.status = PaymentRequest.Status.PAID
        req.save(update_fields=["status", "updated_at"])
    audit("payment.processed", f"payment:{payment.pk}", {"customer": customer.account_number, "method": method}, actor=actor)
    return payment


def _apply_purpose(customer, payment, req):
    from apps.billing.models import Subscription
    from apps.billing.services import activate_from_wallet, apply_upgrade, get_or_create_subscription
    from apps.hotspot.services import record_redemption

    notify(
        customer,
        "payment_received",
        f"Received KSh {payment.amount:,.0f} (ref {payment.provider_txn_id}). Thank you!",
        dedupe_key=f"pay:{payment.pk}",
    )
    if req and req.purpose == PaymentRequest.Purpose.UPGRADE and req.plan:
        sub = Subscription.objects.get(customer=customer)
        apply_upgrade(sub, req.plan)
        return
    plan = req.plan if req and req.plan else None
    if req and req.coupon_id and req.discount:
        customer.adjust_wallet(req.discount, WalletEntry.Kind.CREDIT, f"coupon:{req.coupon.code}")
        record_redemption(req.coupon, req.discount, customer=customer)
    if plan:
        get_or_create_subscription(customer, plan)
    activate_from_wallet(customer, plan)


def _process_hotspot(payment, req):
    from apps.hotspot.services import create_voucher, record_redemption, redeem_voucher
    from apps.plans.models import Plan

    plan = req.plan if req else (
        Plan.objects.filter(is_hotspot=True, is_active=True, price__lte=payment.amount).order_by("-price").first()
    )
    if plan is None:
        payment.status, payment.note = Payment.Status.UNMATCHED, "Amount below cheapest hotspot package"
        payment.save(update_fields=["status", "note"])
        return payment
    phone = normalize_phone(payment.payer_phone) or (req.phone if req else "")
    voucher, code = create_voucher(plan, buyer_phone=phone, buyer=req.customer if req else None)
    if req and req.mac_address:
        redeem_voucher(code, req.mac_address)
    if req and req.coupon_id:
        record_redemption(req.coupon, req.discount, phone=phone)
    if phone:
        from apps.notifications.services import _sms_backend

        try:
            _sms_backend().send(phone, f"Your Zynet Wi-Fi code: {code} ({plan.name}). It works on one device only and can't be shared. Valid {plan.hours} h from first use.")
        except Exception:
            log.exception("Voucher SMS failed")
    payment.status, payment.processed_at, payment.match_method = Payment.Status.PROCESSED, timezone.now(), "hotspot"
    payment.note = f"voucher {voucher.pk} (...{voucher.code_hint})"
    payment.save()
    if req:
        req.status = PaymentRequest.Status.PAID
        req.result = {"voucher_id": voucher.pk, "code": code}
        req.save(update_fields=["status", "result", "updated_at"])
    return payment
