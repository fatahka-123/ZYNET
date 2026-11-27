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
        from apps.staff.alerts import raise_alert

        raise_alert("voucher_sharing", "Wi-Fi code sharing attempts", "info",
                    f"Code ...{voucher.code_hint} was tried on a second device and blocked.", "/admin/audit", "voucher_sharing")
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
        if voucher.auto_topup and not voucher.auto_topup_sent and voucher.buyer_phone:
            voucher.auto_topup_sent = True
            fields.append("auto_topup_sent")
            _start_auto_topup(voucher)
            _tell_buyer(voucher, msg + f" Auto top-up is on: approve the M-Pesa prompt to get your next {voucher.plan.name} code.")
        else:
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


# ---------------- Happy hour, loyalty, suggestions ----------------

def in_happy_hour(now=None):
    from apps.staff.config import cfg

    c = cfg()
    if not c.happy_hour_discount:
        return False
    h = timezone.localtime(now or timezone.now()).hour
    start, end = c.happy_hour_start, c.happy_hour_end
    return (start <= h < end) if start < end else (h >= start or h < end)


def hotspot_price(plan, now=None):
    """Price right now, after any happy-hour discount (rounded to whole shillings, at least KSh 1)."""
    from decimal import ROUND_HALF_UP

    from apps.staff.config import cfg

    if not plan.is_hotspot or not in_happy_hour(now):
        return plan.price
    off = Decimal(100 - cfg().happy_hour_discount) / Decimal(100)
    return max(Decimal(1), (plan.price * off).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def maybe_loyalty_reward(phone):
    """Every Nth paid hotspot package for a phone number earns a free one (the cheapest package)."""
    from apps.notifications.services import _sms_backend
    from apps.plans.models import Plan
    from apps.staff.config import cfg

    every = cfg().loyalty_every
    if not every or not phone:
        return None
    paid = Voucher.objects.filter(buyer_phone=phone, sold_via__in=["mpesa", "gift"]).count()
    if paid == 0 or paid % every:
        return None
    plan = Plan.objects.filter(is_hotspot=True, is_active=True).order_by("price").first()
    if not plan:
        return None
    _, code = create_voucher(plan, buyer_phone=phone, sold_via="loyalty")
    _sms_backend().send(phone, f"Asante! That's your {paid}th Zynet Wi-Fi package, so here's a free {plan.name}: code {code}. "
                               "Enter it on the Zynet Wi-Fi page.")
    audit("voucher.loyalty", phone[-4:], {"after": paid})
    return code


def suggest_package(phone):
    """Suggest the package this number usually buys, or the next size up if they keep running out early."""
    from collections import Counter

    from apps.customers.models import normalize_phone
    from apps.plans.models import Plan

    phone = normalize_phone(phone)
    if not phone:
        return None
    recent = list(Voucher.objects.filter(buyer_phone=phone, sold_via__in=["mpesa", "gift"]).select_related("plan").order_by("-created_at")[:6])
    if not recent:
        return None
    usual = Counter(v.plan_id for v in recent).most_common(1)[0][0]
    plan = next(v.plan for v in recent if v.plan_id == usual)
    ran_out = sum(1 for v in recent if v.plan_id == usual and v.status == Voucher.Status.USED_UP)
    if ran_out >= 2:
        bigger = Plan.objects.filter(is_hotspot=True, is_active=True, price__gt=plan.price).order_by("price").first()
        if bigger:
            return {"plan": bigger.code, "reason": f"You often finish {plan.name} early. {bigger.name} gives you more."}
    return {"plan": plan.code, "reason": "Your usual package"}


def _start_auto_topup(voucher):
    from apps.payments.services import start_hotspot_purchase

    if not voucher.plan.is_active:
        return None
    try:
        return start_hotspot_purchase(voucher.buyer_phone, voucher.plan, voucher.mac_address,
                                      auto_topup=True, renews_voucher=voucher)
    except Exception:  # an M-Pesa hiccup must never break usage tracking
        return None


# ---------- Sponsored Wi-Fi ----------

def active_sponsorship(site=None, today=None):
    from .models import Sponsorship

    today = today or timezone.localdate()
    qs = Sponsorship.objects.filter(is_active=True, starts_on__lte=today, ends_on__gte=today, claims__lt=F("max_claims"))
    if site is not None:
        from django.db.models import Q

        qs = qs.filter(Q(sites=site) | Q(sites__isnull=True))
    return qs.select_related("plan").order_by("claims").first()


@transaction.atomic
def claim_sponsored(sponsorship_id, phone, today=None):
    """One free sponsored package per phone per sponsor per day. The code goes by SMS, which also proves the number."""
    from django.db import IntegrityError

    from .models import SponsoredClaim, Sponsorship

    today = today or timezone.localdate()
    sp = Sponsorship.objects.select_for_update().filter(pk=sponsorship_id, is_active=True,
                                                        starts_on__lte=today, ends_on__gte=today).first()
    if not sp or sp.claims >= sp.max_claims:
        raise ValueError("This free offer has ended. Buy a package from KSh 10.")
    try:
        with transaction.atomic():
            SponsoredClaim.objects.create(sponsorship=sp, phone=phone, day=today)
    except IntegrityError:
        raise ValueError("You've already had today's free Wi-Fi from this sponsor. Come back tomorrow.")
    voucher, code = create_voucher(sp.plan, buyer_phone=phone, sold_via="sponsored")
    voucher.sponsor = sp
    voucher.save(update_fields=["sponsor"])
    sp.claims += 1
    if sp.claims >= sp.max_claims:
        sp.is_active = False
        from apps.staff.alerts import raise_alert

        raise_alert("sponsor_done", f"Sponsored Wi-Fi by {sp.name} has used its budget", "info",
                    f"{sp.claims} free packages given. Renew the campaign or invoice the sponsor.", "/admin/sponsors",
                    f"sponsor_done:{sp.pk}")
    sp.save(update_fields=["claims", "is_active"])
    _tell_buyer(voucher, f"Free Zynet Wi-Fi from {sp.name}! Code: {code} ({sp.plan.name}). "
                         "Enter it on the Zynet Wi-Fi page. One device only.")
    return voucher
