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
    from .models import PaymentClaim

    claim = (PaymentClaim.objects.filter(provider=payment.provider, txn_id__iexact=payment.provider_txn_id,
                                         amount=payment.amount, status="pending").select_related("customer").first())
    if claim:
        return claim.customer, "claimed_txn"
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

    if req and req.purpose == PaymentRequest.Purpose.AGENT_FLOAT and req.agent_id:
        return _process_agent_float(payment, req)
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
        from apps.staff.alerts import raise_alert

        raise_alert("payment_unmatched", "Payments need matching", "warning",
                    f"KSh {payment.amount:,.0f} from {payment.payer_name or payment.payer_phone or 'unknown'} "
                    f"(ref '{payment.reference}') couldn't be matched to a customer.", "/admin/payments?status=unmatched",
                    "payment_unmatched")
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
    _close_claims(payment, customer)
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
    from apps.billing.services import collect_instalments

    if req and req.purpose == PaymentRequest.Purpose.EQUIPMENT:
        collect_instalments(customer=customer, force=True)
        return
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
    collect_instalments(customer=customer)  # any money left over pays a due equipment instalment


def _process_agent_float(payment, req):
    """Agent paid by M-Pesa to load float: credit it instantly so they can keep selling."""
    from apps.agents.models import Agent, AgentSale

    agent = Agent.objects.select_for_update().get(pk=req.agent_id)
    agent.float_balance += payment.amount
    agent.save(update_fields=["float_balance"])
    AgentSale.objects.create(agent=agent, kind="float_topup", amount=payment.amount, reference=payment.provider_txn_id)
    payment.status, payment.processed_at, payment.note = Payment.Status.PROCESSED, timezone.now(), f"Agent float: {agent.business_name}"
    payment.save()
    req.status = PaymentRequest.Status.PAID
    req.save(update_fields=["status", "updated_at"])
    audit("agent.float_paid", agent.business_name, {"amount": str(payment.amount)})
    return payment


def _process_hotspot(payment, req):
    from apps.hotspot.services import create_voucher, record_redemption
    from apps.plans.models import Plan

    plan = req.plan if req else (
        Plan.objects.filter(is_hotspot=True, is_active=True, price__lte=payment.amount).order_by("-price").first()
    )
    if plan is None:
        payment.status, payment.note = Payment.Status.UNMATCHED, "Amount below cheapest hotspot package"
        payment.save(update_fields=["status", "note"])
        return payment
    payer = normalize_phone(payment.payer_phone) or (req.phone if req else "")
    gift_to = req.recipient_phone if req and req.recipient_phone else ""
    phone = gift_to or payer
    voucher, code = create_voucher(plan, buyer_phone=phone, buyer=req.customer if req else None,
                                   sold_via="gift" if gift_to else ("auto_topup" if req and req.renews_voucher_id else "mpesa"))
    if req and (req.auto_topup or req.renews_voucher_id):
        voucher.auto_topup = req.auto_topup
        if req.renews_voucher_id and req.renews_voucher.mac_address:
            voucher.mac_address = req.renews_voucher.mac_address  # same device, ready to continue
        voucher.save(update_fields=["auto_topup", "mac_address"])
    if req and req.coupon_id:
        record_redemption(req.coupon, req.discount, phone=phone)
    if phone:
        from apps.notifications.services import _sms_backend

        try:
            if gift_to:
                _sms_backend().send(phone, f"Someone sent you Zynet Wi-Fi! Code: {code} ({plan.name}). Join the Zynet Wi-Fi "
                                           "and enter it on the Zynet Wi-Fi page. Works on one device only.")
                if payer:
                    _sms_backend().send(payer, f"Your Zynet Wi-Fi gift ({plan.name}) was sent to {gift_to[:5]}****{gift_to[-3:]}.")
            elif req and req.renews_voucher_id:
                _sms_backend().send(phone, f"Zynet Wi-Fi auto top-up: your next code is {code} ({plan.name}). "
                                           "Enter it on the Zynet Wi-Fi page when your current package finishes.")
            else:
                _sms_backend().send(phone, f"Zynet Wi-Fi code: {code}. Enter it on the Zynet Wi-Fi page to start your {plan.name} package. Works on one device only; don't share it.")
        except Exception:
            log.exception("Voucher SMS failed")
        from apps.hotspot.services import maybe_loyalty_reward

        maybe_loyalty_reward(payer)
    payment.status, payment.processed_at, payment.match_method = Payment.Status.PROCESSED, timezone.now(), "hotspot"
    payment.note = f"voucher {voucher.pk} (...{voucher.code_hint})"
    payment.save()
    if req:
        req.status = PaymentRequest.Status.PAID
        req.result = {"voucher_id": voucher.pk}  # the code itself only goes to the buyer's phone
        req.save(update_fields=["status", "result", "updated_at"])
    return payment


def _close_claims(payment, customer):
    from .models import PaymentClaim

    for claim in PaymentClaim.objects.filter(provider=payment.provider, txn_id__iexact=payment.provider_txn_id, status="pending"):
        if claim.customer_id == customer.pk:
            claim.status, claim.payment, claim.resolved_at = "verified", payment, timezone.now()
            claim.note = "Confirmed"
        else:
            claim.status, claim.resolved_at = "rejected", timezone.now()
            claim.note = "This transaction belongs to another account"
        claim.save()


def claim_bank_payment(customer, txn_id, amount):
    """
    A home customer says "I paid by bank, here's the transaction ID". Returns (claim, message).
    Verified at once if we already hold the payment or the bank's API confirms it; otherwise it waits
    and is matched automatically when the bank's notice or statement arrives.
    """
    from decimal import Decimal, InvalidOperation

    from .bank_verify import verify_with_bank
    from .models import PaymentClaim

    txn_id = re.sub(r"\s+", "", str(txn_id or "")).upper()[:80]
    try:
        amount = Decimal(str(amount)).quantize(Decimal("1"))
    except (InvalidOperation, ValueError):
        raise ValueError("Enter the amount you paid")
    if len(txn_id) < 6 or amount <= 0:
        raise ValueError("Enter the full transaction ID from your bank and the amount you paid")
    if PaymentClaim.objects.filter(customer=customer, status="pending").count() >= 3:
        raise ValueError("You already have payments waiting for the bank. We'll confirm them shortly.")

    existing = Payment.objects.filter(provider=Payment.Provider.BANK, provider_txn_id__iexact=txn_id).first()
    if existing:
        if existing.customer_id == customer.pk:
            return None, "This payment is already on your account."
        if existing.customer_id or existing.status != Payment.Status.UNMATCHED:
            audit("claim.rejected", customer.account_number, {"txn": txn_id, "why": "belongs to another"})
            raise ValueError("This transaction is already linked to another account. Contact support if this is wrong.")
        if existing.amount != amount:
            audit("claim.rejected", customer.account_number, {"txn": txn_id, "why": "amount mismatch"})
            raise ValueError("The amount doesn't match this transaction. Check your bank message and try again.")
        claim = PaymentClaim.objects.create(customer=customer, txn_id=txn_id, amount=amount)
        process_payment(existing.pk, assigned_customer=customer)
        claim.refresh_from_db()
        audit("claim.verified", customer.account_number, {"txn": txn_id, "via": "received"})
        return claim, "Payment confirmed. Your internet is being switched on now."

    claim = PaymentClaim.objects.create(customer=customer, txn_id=txn_id, amount=amount)
    bank = verify_with_bank(txn_id)
    if bank and bank.get("found"):
        if Decimal(str(bank["amount"])).quantize(Decimal("1")) != amount:
            claim.status, claim.note, claim.resolved_at = "rejected", "Amount doesn't match the bank's record", timezone.now()
            claim.save()
            raise ValueError("The amount doesn't match what the bank shows for this transaction.")
        ingest_payment("bank", txn_id, bank["amount"], payer_name=bank.get("payer_name", ""),
                       reference=customer.account_number, raw=bank.get("raw", {}))
        claim.refresh_from_db()
        audit("claim.verified", customer.account_number, {"txn": txn_id, "via": "bank_api"})
        return claim, "Payment confirmed by your bank. Your internet is being switched on now."
    audit("claim.pending", customer.account_number, {"txn": txn_id})
    return claim, ("We're waiting for the bank to confirm this transaction. Your internet switches on automatically "
                   "the moment it does, and we'll send you an SMS.")
