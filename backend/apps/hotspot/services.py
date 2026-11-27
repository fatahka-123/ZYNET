from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.audit.models import audit
from apps.network.radius import backend as radius
from apps.notifications.services import notify

from .models import Coupon, CouponRedemption, Voucher, hash_code, new_code


class CouponError(ValueError):
    pass


def create_voucher(plan, buyer_phone="", buyer=None, sold_via="mpesa"):
    """Returns (voucher, plain_code). The plain code is shown/sent once and never stored."""
    for _ in range(5):
        code = new_code()
        h = hash_code(code)
        if not Voucher.objects.filter(code_hash=h).exists():
            break
    voucher = Voucher.objects.create(
        code_hash=h, code_hint=code[-4:], plan=plan, buyer_phone=buyer_phone, buyer=buyer, sold_via=sold_via
    )
    audit("voucher.created", f"voucher:{voucher.pk}", {"plan": plan.code, "via": sold_via})
    return voucher, code


@transaction.atomic
def redeem_voucher(code, mac_address="", now=None):
    """Start (or resume) a voucher session. The clock starts at first use."""
    now = now or timezone.now()
    voucher = Voucher.objects.select_for_update().filter(code_hash=hash_code(code)).first()
    if voucher is None:
        raise ValueError("Voucher code not recognised")
    if voucher.status == Voucher.Status.ACTIVE and voucher.expires_at and voucher.expires_at <= now:
        voucher.status = Voucher.Status.EXPIRED
        voucher.save(update_fields=["status"])
    if voucher.status in (Voucher.Status.EXPIRED, Voucher.Status.REVOKED):
        raise ValueError("This voucher has expired")
    if voucher.status == Voucher.Status.UNUSED:
        voucher.status = Voucher.Status.ACTIVE
        voucher.activated_at = now
        voucher.expires_at = now + timedelta(hours=voucher.plan.hours)
    if mac_address:
        voucher.mac_address = mac_address.upper()
    voucher.save()
    clean = code.strip().upper().replace("-", "").replace(" ", "")
    radius().upsert_user(clean, clean, voucher.plan.rate_limit, voucher.expires_at, kind="hotspot")
    return voucher


def expire_vouchers(now=None):
    now = now or timezone.now()
    return Voucher.objects.filter(status=Voucher.Status.ACTIVE, expires_at__lte=now).update(
        status=Voucher.Status.EXPIRED
    )


def price_with_coupon(code, plan, customer=None, phone="", now=None):
    """Validate a coupon and return (final_price, discount, coupon). Raises CouponError."""
    now = now or timezone.now()
    coupon = Coupon.objects.filter(code=code.strip().upper(), is_active=True).first()
    if coupon is None:
        raise CouponError("Coupon not found")
    if coupon.valid_from and now < coupon.valid_from or coupon.valid_until and now > coupon.valid_until:
        raise CouponError("Coupon is not valid right now")
    if coupon.max_uses is not None and coupon.used_count >= coupon.max_uses:
        raise CouponError("Coupon has been fully used")
    if plan.is_hotspot and not coupon.hotspot_allowed or not plan.is_hotspot and not coupon.subscription_allowed:
        raise CouponError("Coupon does not apply to this plan")
    if plan.price < coupon.min_price:
        raise CouponError("Plan is below the coupon minimum")
    if coupon.one_per_customer:
        used = CouponRedemption.objects.filter(coupon=coupon)
        if customer and used.filter(customer=customer).exists() or phone and used.filter(phone=phone).exists():
            raise CouponError("You have already used this coupon")
    if coupon.first_payment_only and customer and customer.wallet_entries.filter(kind="payment").exists():
        raise CouponError("Coupon is for first payments only")
    if coupon.kind == Coupon.Kind.PERCENT:
        discount = (plan.price * coupon.value / Decimal(100)).quantize(Decimal("1"))
    elif coupon.kind == Coupon.Kind.FIXED:
        discount = coupon.value
    else:
        raise CouponError("This coupon gives free time; redeem it in the app instead")
    discount = min(discount, plan.price)
    return plan.price - discount, discount, coupon


@transaction.atomic
def record_redemption(coupon, discount, customer=None, phone=""):
    Coupon.objects.filter(pk=coupon.pk).update(used_count=F("used_count") + 1)
    return CouponRedemption.objects.create(coupon=coupon, customer=customer, phone=phone, discount=discount)


@transaction.atomic
def redeem_free_hours(customer, code, now=None):
    """Free-time coupons (outage apologies, promotions) extend the customer's subscription."""
    from apps.billing.models import Subscription

    now = now or timezone.now()
    coupon = Coupon.objects.select_for_update().filter(code=code.strip().upper(), is_active=True).first()
    if not coupon or coupon.kind != Coupon.Kind.FREE_HOURS:
        raise CouponError("Coupon not found")
    if coupon.valid_until and now > coupon.valid_until:
        raise CouponError("Coupon has expired")
    if coupon.max_uses is not None and coupon.used_count >= coupon.max_uses:
        raise CouponError("Coupon has been fully used")
    if CouponRedemption.objects.filter(coupon=coupon, customer=customer).exists():
        raise CouponError("You have already used this coupon")
    sub = Subscription.objects.select_for_update().filter(customer=customer).first()
    if not sub:
        raise CouponError("You need a plan before adding free time")
    base = sub.expires_at if sub.expires_at and sub.expires_at > now else now
    sub.expires_at = base + timedelta(hours=int(coupon.value))
    sub.status = Subscription.Status.ACTIVE
    sub.save()
    from apps.billing.services import sync_radius

    sync_radius(sub)
    record_redemption(coupon, Decimal(0), customer=customer)
    notify(customer, "free_time", f"{int(coupon.value)} free hours added. Now active until {timezone.localtime(sub.expires_at):%a %d %b %H:%M}.")
    return sub
