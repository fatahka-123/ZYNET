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
        code_hash=h, code_hint=code[-4:], plan=plan, buyer_phone=buyer_phone, buyer=buyer, sold_via=sold_via,
        data_limit_mb=plan.data_cap_mb,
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
    if voucher.status == Voucher.Status.USED_UP:
        raise ValueError("The data on this code is used up. Buy a new package to keep browsing.")
    if voucher.status in (Voucher.Status.EXPIRED, Voucher.Status.REVOKED):
        raise ValueError("This code has expired. Buy a new package to keep browsing.")
    mac = (mac_address or "").strip().upper().replace("-", ":")
    if voucher.mac_address and mac and mac != voucher.mac_address:
        audit("voucher.share_blocked", f"voucher:{voucher.pk}", {"mac": mac})
        raise ValueError("This code is already in use on another device. Each code works on one device only.")
    if voucher.status == Voucher.Status.UNUSED:
        voucher.status = Voucher.Status.ACTIVE
        voucher.activated_at = now
        voucher.expires_at = now + timedelta(hours=voucher.plan.hours)
    if mac and not voucher.mac_address:
        voucher.mac_address = mac  # locked to this device from now on
    voucher.save()
    clean = code.strip().upper().replace("-", "").replace(" ", "")
    radius().upsert_user(clean, clean, voucher.plan.rate_limit, voucher.expires_at, kind="hotspot",
                         data_limit_mb=voucher.remaining_mb if voucher.data_limit_mb else None, lock_mac=voucher.mac_address)
    return voucher


LOW_TIME = timedelta(minutes=15)


def _tell_buyer(voucher, text):
    from apps.notifications.services import _sms_backend

    phone = voucher.buyer_phone or (voucher.buyer and voucher.buyer.phone)
    if phone:
        try:
            _sms_backend().send(phone, text)
        except Exception:  # never block usage tracking on SMS
            pass


def mb(n):
    return f"{n / 1024:.1f} GB" if n >= 1024 else f"{n} MB"


def apply_voucher_usage(voucher, used_mb, now=None):
    """Called with fresh usage (from RADIUS accounting). Sends 'almost finished' and 'finished' alerts once each."""
    now = now or timezone.now()
    voucher.used_mb = max(voucher.used_mb, int(used_mb))
    voucher.last_usage_at = now
    fields = ["used_mb", "last_usage_at"]
    limit = voucher.data_limit_mb
    left_time = voucher.expires_at - now if voucher.expires_at else None
    from apps.staff.config import cfg

    share = cfg().low_data_percent / 100
    if limit and voucher.used_mb >= limit:
        voucher.status = Voucher.Status.USED_UP
        fields.append("status")
        if not voucher.finished_notified:
            voucher.finished_notified = True
            fields.append("finished_notified")
            _tell_buyer(voucher, f"Zynet Wi-Fi: your {voucher.plan.name} data is finished. "
                                 "Tap the Zynet Wi-Fi page or go to wifi.zynet.co.ke to buy another package.")
    elif not voucher.low_notified and (
        (limit and voucher.used_mb >= limit * share) or (left_time is not None and left_time <= LOW_TIME)
    ):
        voucher.low_notified = True
        fields.append("low_notified")
        if limit and voucher.used_mb >= limit * share:
            msg = f"Zynet Wi-Fi: only {mb(limit - voucher.used_mb)} left on your {voucher.plan.name} package."
        else:
            msg = f"Zynet Wi-Fi: your {voucher.plan.name} package ends in {int(left_time.total_seconds() // 60)} minutes."
        _tell_buyer(voucher, msg + " Buy more at wifi.zynet.co.ke so you stay connected.")
    voucher.save(update_fields=fields)
    return voucher


def update_voucher_usage():
    """Every 5 minutes: read hotspot usage from FreeRADIUS accounting and apply it to each active code."""
    from django.conf import settings
    from django.db import connections

    if "radius" not in settings.DATABASES:
        return 0
    active = {v.code_hash: v for v in Voucher.objects.filter(status=Voucher.Status.ACTIVE).select_related("plan", "buyer")}
    if not active:
        return 0
    with connections["radius"].cursor() as cur:
        cur.execute("SELECT username, COALESCE(SUM(acctinputoctets + acctoutputoctets), 0), MAX(callingstationid) FROM radacct "
                    "WHERE acctstarttime > now() - interval '45 days' GROUP BY username")
        rows = cur.fetchall()
    n = 0
    for username, total, mac in rows:
        v = active.get(hash_code(username))
        if not v:
            continue
        if mac and not v.mac_address:
            # Code was entered without the device being known (e.g. from a QR card): lock it to the device now.
            v.mac_address = str(mac).upper().replace("-", ":")[:17]
            v.save(update_fields=["mac_address"])
            radius().upsert_user(username, username, v.plan.rate_limit, v.expires_at, kind="hotspot",
                                 data_limit_mb=v.remaining_mb if v.data_limit_mb else None, lock_mac=v.mac_address)
        apply_voucher_usage(v, int(total) // 1_048_576)
        n += 1
    return n


def session_for_mac(mac, now=None):
    now = now or timezone.now()
    mac = (mac or "").strip().upper().replace("-", ":")
    if not mac:
        return None
    v = (Voucher.objects.filter(mac_address=mac).exclude(status=Voucher.Status.UNUSED)
         .select_related("plan").order_by("-activated_at").first())
    if not v:
        return None
    if v.status == Voucher.Status.ACTIVE and v.expires_at and v.expires_at <= now:
        v.status = Voucher.Status.EXPIRED
        v.save(update_fields=["status"])
    return v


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
