"""
Subscription engine: buy, renew, upgrade, downgrade and expire.
Rule: every payment lands in the wallet first; plans are then bought from the wallet.
"""
import math
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.audit.models import audit
from apps.customers.models import Customer, WalletEntry
from apps.network.radius import backend as radius
from apps.notifications.services import notify
from apps.plans.models import Plan

from .models import Subscription

MAX_PREPAID_PERIODS = 12


def address_list_for(customer):
    return "safe-browsing" if customer.safe_browsing else ""


def sync_radius(sub):
    """Push the subscription's current state to RADIUS (after settings changes, free time, resume)."""
    radius().upsert_user(sub.pppoe_username, sub.pppoe_password, sub.plan.rate_limit, sub.expires_at,
                         address_list=address_list_for(sub.customer))


def get_or_create_subscription(customer: Customer, plan: Plan) -> Subscription:
    sub = Subscription.objects.filter(customer=customer).first()
    if sub:
        return sub
    return Subscription.objects.create(
        customer=customer, plan=plan, pppoe_username=customer.account_number.lower()
    )


@transaction.atomic
def purchase_period(customer: Customer, plan: Plan, now=None, reference="") -> Subscription:
    """Charge the wallet for one period of `plan` and extend service. Early payers keep their days."""
    now = now or timezone.now()
    sub = Subscription.objects.select_for_update().filter(customer=customer).first()
    if sub is None:
        sub = get_or_create_subscription(customer, plan)
    customer.adjust_wallet(-plan.price, WalletEntry.Kind.PLAN, reference or f"plan:{plan.code}")

    speed_changed = sub.plan_id != plan.id and sub.status == Subscription.Status.ACTIVE
    base = sub.expires_at if (sub.expires_at and sub.expires_at > now and sub.status == Subscription.Status.ACTIVE) else now
    sub.plan = plan
    if sub.scheduled_plan_id == plan.id:
        sub.scheduled_plan = None
    sub.started_at = sub.started_at or now
    sub.expires_at = base + timedelta(hours=plan.hours)
    sub.status = Subscription.Status.ACTIVE
    sub.save()

    rad = radius()
    rad.upsert_user(sub.pppoe_username, sub.pppoe_password, plan.rate_limit, sub.expires_at,
                    address_list=address_list_for(customer))
    if speed_changed:
        rad.change_speed(sub.pppoe_username, plan.rate_limit)
    audit("subscription.purchased", customer.account_number, {"plan": plan.code, "expires_at": sub.expires_at.isoformat()})
    return sub


def activate_from_wallet(customer: Customer, plan: Plan | None = None, now=None) -> int:
    """
    After money arrives: buy as many periods as the wallet covers (prepaying months is allowed).
    Returns the number of periods bought.
    """
    customer.refresh_from_db()
    sub = Subscription.objects.filter(customer=customer).first()
    if sub and sub.status in (Subscription.Status.PAUSED, Subscription.Status.SUSPENDED):
        return 0  # money waits in the wallet; it is used when the plan resumes or is reconnected
    plan = plan or (sub and (sub.scheduled_plan or sub.plan))
    if plan is None:
        return 0
    bought = 0
    while customer.wallet_balance >= plan.price and bought < MAX_PREPAID_PERIODS:
        sub = purchase_period(customer, plan, now=now)
        bought += 1
        customer.refresh_from_db()
    if bought:
        notify(
            customer,
            "service_active",
            f"Your {plan.name} internet is active until {timezone.localtime(sub.expires_at):%a %d %b %H:%M}. "
            f"Wallet balance: KSh {customer.wallet_balance:,.0f}.",
        )
    return bought


def upgrade_quote(sub: Subscription, new_plan: Plan, now=None) -> dict:
    """Prorated price to move to `new_plan` for the time left, keeping the renewal date."""
    now = now or timezone.now()
    if not sub.expires_at or sub.expires_at <= now or sub.status != Subscription.Status.ACTIVE:
        return {"allowed": False, "reason": "No active period to upgrade; buy the new plan instead."}
    if new_plan.price <= sub.plan.price:
        return {"allowed": False, "reason": "Lower plans are scheduled for your next renewal."}
    remaining_hours = (sub.expires_at - now).total_seconds() / 3600
    credit = Decimal(sub.plan.price) * Decimal(remaining_hours / sub.plan.hours)
    new_cost = Decimal(new_plan.price) * Decimal(remaining_hours / new_plan.hours)
    amount = Decimal(math.ceil(max(Decimal(0), new_cost - credit) - Decimal("0.005")))
    return {
        "allowed": True,
        "current_plan": sub.plan.code,
        "new_plan": new_plan.code,
        "remaining_days": round(remaining_hours / 24, 1),
        "unused_credit": round(credit, 2),
        "new_plan_cost_for_remaining": round(new_cost, 2),
        "amount_to_pay": amount,
        "renewal_date_unchanged": sub.expires_at,
    }


@transaction.atomic
def apply_upgrade(sub: Subscription, new_plan: Plan, now=None) -> Subscription:
    quote = upgrade_quote(sub, new_plan, now)
    if not quote["allowed"]:
        raise ValueError(quote["reason"])
    customer = sub.customer
    if quote["amount_to_pay"] > 0:
        customer.adjust_wallet(-quote["amount_to_pay"], WalletEntry.Kind.UPGRADE, f"upgrade:{new_plan.code}")
    sub.plan = new_plan
    sub.save(update_fields=["plan", "updated_at"])
    radius().change_speed(sub.pppoe_username, new_plan.rate_limit)
    audit("subscription.upgraded", customer.account_number, {"to": new_plan.code, "paid": str(quote["amount_to_pay"])})
    notify(customer, "upgraded", f"Upgraded to {new_plan.name} ({new_plan.download_mbps} Mbps). Enjoy the extra speed!")
    return sub


def schedule_downgrade(sub: Subscription, new_plan: Plan) -> Subscription:
    sub.scheduled_plan = new_plan
    sub.save(update_fields=["scheduled_plan", "updated_at"])
    audit("subscription.downgrade_scheduled", sub.customer.account_number, {"to": new_plan.code})
    return sub


def expire_subscriptions(now=None) -> dict:
    """Run every few minutes: auto-renew from wallet, else grace, else cut off."""
    now = now or timezone.now()
    from apps.staff.config import cfg

    grace = timedelta(hours=cfg().grace_hours)
    counts = {"renewed": 0, "grace": 0, "expired": 0}

    due = Subscription.objects.select_related("customer", "plan", "scheduled_plan").filter(
        status=Subscription.Status.ACTIVE, expires_at__lte=now
    )
    for sub in due:
        customer = sub.customer
        plan = sub.scheduled_plan or sub.plan
        if customer.auto_renew and customer.wallet_balance >= plan.price:
            sub.status = Subscription.Status.EXPIRED  # renew starts a fresh period from now
            sub.save(update_fields=["status"])
            purchase_period(customer, plan, now=now, reference="auto-renew")
            counts["renewed"] += 1
        else:
            sub.status = Subscription.Status.GRACE
            sub.save(update_fields=["status", "updated_at"])
            counts["grace"] += 1

    ended = Subscription.objects.select_related("customer").filter(
        status=Subscription.Status.GRACE, expires_at__lte=now - grace
    )
    for sub in ended:
        sub.status = Subscription.Status.EXPIRED
        sub.save(update_fields=["status", "updated_at"])
        radius().disable_user(sub.pppoe_username)
        audit("subscription.expired", sub.customer.account_number)
        notify(
            sub.customer,
            "expired",
            f"Your internet is paused. Pay KSh {sub.plan.price:,.0f} to Paybill {settings.ISP['PAYBILL_NUMBER']}, "
            f"account {sub.customer.account_number}, and you're back online in seconds.",
        )
        counts["expired"] += 1
    return counts


# ---------------- Borrow-a-day ----------------

LOAN_HOURS = 24
MIN_PAID_PERIODS_FOR_LOAN = 2


def loan_eligibility(customer, now=None):
    from .models import Loan

    now = now or timezone.now()
    sub = Subscription.objects.filter(customer=customer).select_related("plan").first()
    if not sub or sub.status in (Subscription.Status.SUSPENDED, Subscription.Status.PAUSED, Subscription.Status.PENDING):
        return {"eligible": False, "reason": "Borrow-a-day needs an existing plan."}
    if Loan.objects.filter(customer=customer, status=Loan.Status.OPEN).exists():
        return {"eligible": False, "reason": "Repay your current borrowed day first."}
    if customer.wallet_entries.filter(kind=WalletEntry.Kind.PLAN).count() < MIN_PAID_PERIODS_FOR_LOAN:
        return {"eligible": False, "reason": "Available after your first two paid renewals."}
    if sub.status == Subscription.Status.ACTIVE and sub.expires_at > now + timedelta(hours=24):
        return {"eligible": False, "reason": "You still have more than a day of service."}
    amount = Decimal(math.ceil(sub.plan.price * LOAN_HOURS / sub.plan.hours))
    return {"eligible": True, "amount": amount, "hours": LOAN_HOURS}


@transaction.atomic
def borrow_a_day(customer, now=None):
    from .models import Loan

    now = now or timezone.now()
    check = loan_eligibility(customer, now)
    if not check["eligible"]:
        raise ValueError(check["reason"])
    sub = Subscription.objects.select_for_update().get(customer=customer)
    base = sub.expires_at if sub.expires_at and sub.expires_at > now else now
    sub.expires_at = base + timedelta(hours=LOAN_HOURS)
    sub.status = Subscription.Status.ACTIVE
    sub.save()
    sync_radius(sub)
    loan = Loan.objects.create(customer=customer, amount=check["amount"], hours=LOAN_HOURS)
    audit("loan.created", customer.account_number, {"amount": str(loan.amount)})
    notify(customer, "loan", f"You're online for 24 more hours. KSh {loan.amount:,.0f} will be taken from your next payment.")
    return loan


def repay_open_loans(customer):
    """Called whenever money arrives: settle borrowed days first."""
    from .models import Loan

    customer.refresh_from_db()
    for loan in Loan.objects.filter(customer=customer, status=Loan.Status.OPEN).order_by("created_at"):
        if customer.wallet_balance < loan.amount:
            break
        customer.adjust_wallet(-loan.amount, WalletEntry.Kind.LOAN, f"loan:{loan.pk}")
        loan.status, loan.repaid_at = Loan.Status.REPAID, timezone.now()
        loan.save(update_fields=["status", "repaid_at"])


# ---------------- Pause (travel) ----------------

def _max_pause_days():
    from apps.staff.config import cfg

    return cfg().max_pause_days


@transaction.atomic
def pause_subscription(customer, days, now=None):
    now = now or timezone.now()
    sub = Subscription.objects.select_for_update().get(customer=customer)
    if sub.status != Subscription.Status.ACTIVE or sub.expires_at <= now:
        raise ValueError("Only an active plan can be paused.")
    if sub.pause_year != now.year:
        sub.pause_year, sub.pause_days_used = now.year, 0
    max_days = _max_pause_days()
    if days < 1 or sub.pause_days_used + days > max_days:
        raise ValueError(f"You can pause up to {max_days - sub.pause_days_used} more days this year.")
    sub.paused_remaining_seconds = int((sub.expires_at - now).total_seconds())
    sub.paused_until = now + timedelta(days=days)
    sub.pause_days_used += days
    sub.status = Subscription.Status.PAUSED
    sub.save()
    radius().disable_user(sub.pppoe_username)
    audit("subscription.paused", customer.account_number, {"days": days})
    notify(customer, "paused", f"Plan paused until {timezone.localtime(sub.paused_until):%a %d %b}. Your remaining days are kept.")
    return sub


@transaction.atomic
def resume_subscription(customer, now=None):
    now = now or timezone.now()
    sub = Subscription.objects.select_for_update().get(customer=customer)
    if sub.status != Subscription.Status.PAUSED:
        raise ValueError("Plan is not paused.")
    sub.expires_at = now + timedelta(seconds=sub.paused_remaining_seconds)
    sub.status, sub.paused_until, sub.paused_remaining_seconds = Subscription.Status.ACTIVE, None, 0
    sub.save()
    sync_radius(sub)
    audit("subscription.resumed", customer.account_number)
    notify(customer, "resumed", f"Welcome back! Online until {timezone.localtime(sub.expires_at):%a %d %b %H:%M}.")
    return sub


def resume_due_pauses(now=None):
    now = now or timezone.now()
    n = 0
    for sub in Subscription.objects.filter(status=Subscription.Status.PAUSED, paused_until__lte=now).select_related("customer"):
        resume_subscription(sub.customer, now)
        n += 1
    return n


# ---------------- Off-peak boost ----------------

def offpeak_boost(start: bool):
    """01:00 doubles every active customer's speed live (CoA); 06:00 puts it back."""
    n = 0
    for sub in Subscription.objects.filter(status=Subscription.Status.ACTIVE).select_related("plan"):
        p = sub.plan
        rate = f"{p.upload_mbps * 2}M/{p.download_mbps * 2}M" if start else p.rate_limit
        radius().change_speed(sub.pppoe_username, rate)
        n += 1
    audit("network.offpeak_boost", "all", {"start": start, "customers": n})
    return n


# ---------------- Referral rewards ----------------



def reward_referral_if_first_payment(customer):
    """When a referred customer makes their first payment, both sides get credit, once."""
    if not customer.referred_by_id:
        return False
    if customer.wallet_entries.filter(kind=WalletEntry.Kind.REFERRAL).exists():
        return False
    if customer.payments.filter(status="processed").count() != 1:
        return False
    from apps.staff.config import cfg

    c = cfg()
    REFERRAL_REWARD, WELCOME_REWARD = c.referral_reward, c.welcome_reward
    referrer = customer.referred_by
    referrer.adjust_wallet(REFERRAL_REWARD, WalletEntry.Kind.REFERRAL, f"referred:{customer.account_number}")
    customer.adjust_wallet(WELCOME_REWARD, WalletEntry.Kind.REFERRAL, f"welcome-from:{referrer.account_number}")
    notify(referrer, "referral", f"{customer.full_name.split()[0]} joined Zynet with your code. KSh {REFERRAL_REWARD:,.0f} added to your wallet!")
    audit("referral.rewarded", customer.account_number, {"referrer": referrer.account_number})
    return True


# ---------------- Pause requests (admin approval) ----------------

def request_pause(customer, days, start_date, reason="", now=None):
    from .models import PauseRequest

    now = now or timezone.now()
    sub = Subscription.objects.filter(customer=customer).first()
    if not sub or sub.status != Subscription.Status.ACTIVE:
        raise ValueError("Only an active plan can be paused.")
    if start_date < timezone.localdate(now) or start_date > timezone.localdate(now) + timedelta(days=60):
        raise ValueError("Choose a start date between today and 60 days from now.")
    used = sub.pause_days_used if sub.pause_year == now.year else 0
    max_days = _max_pause_days()
    if days < 1 or used + days > max_days:
        raise ValueError(f"You can pause up to {max_days - used} more days this year.")
    if PauseRequest.objects.filter(customer=customer, status__in=["pending", "approved"]).exists():
        raise ValueError("You already have a pause request waiting.")
    req = PauseRequest.objects.create(customer=customer, days=days, start_date=start_date, reason=reason[:255])
    audit("pause.requested", customer.account_number, {"days": days, "start": str(start_date)})
    from apps.staff.alerts import raise_alert

    raise_alert("pause_requests", "Pause requests waiting for approval", "info",
                f"{customer.full_name} asked to pause for {days} days.", "/admin/pauses", "pause_requests")
    notify(customer, "pause_requested", f"We've received your request to pause for {days} days from {start_date:%a %d %b}. "
                                        "You'll get an SMS when it's approved.")
    return req


@transaction.atomic
def decide_pause(req, approve, staff, note="", now=None):
    from .models import PauseRequest

    now = now or timezone.now()
    req = PauseRequest.objects.select_for_update().get(pk=req.pk)
    if req.status != PauseRequest.Status.PENDING:
        raise ValueError("This request has already been decided.")
    req.decided_by, req.decided_at, req.staff_note = staff, now, note[:255]
    if not approve:
        req.status = PauseRequest.Status.REJECTED
        req.save()
        msg = "Your pause request was not approved."
        notify(req.customer, "pause_rejected", msg + (f" Note: {note}" if note else " Contact support for help."))
        audit("pause.rejected", req.customer.account_number, {"note": note}, actor=staff)
        return req
    req.status = PauseRequest.Status.APPROVED
    req.save()
    audit("pause.approved", req.customer.account_number, {"days": req.days}, actor=staff)
    if req.start_date <= timezone.localdate(now):
        start_approved_pause(req, now)
    else:
        notify(req.customer, "pause_approved", f"Approved: your plan will pause on {req.start_date:%a %d %b} for {req.days} days.")
    return req


def start_approved_pause(req, now=None):
    from .models import PauseRequest

    pause_subscription(req.customer, req.days, now=now)
    req.status = PauseRequest.Status.ACTIVE
    req.save(update_fields=["status"])


def start_due_pauses(now=None):
    from .models import PauseRequest

    now = now or timezone.now()
    n = 0
    for req in PauseRequest.objects.filter(status="approved", start_date__lte=timezone.localdate(now)).select_related("customer"):
        try:
            start_approved_pause(req, now)
            n += 1
        except ValueError:
            req.status, req.staff_note = PauseRequest.Status.CANCELLED, "Plan was not active on the start date"
            req.save(update_fields=["status", "staff_note"])
    return n


# ---------- Equipment on instalments ----------

def _add_month(d):
    import calendar

    y, m = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
    return d.replace(year=y, month=m, day=min(d.day, calendar.monthrange(y, m)[1]))


@transaction.atomic
def create_equipment_plan(customer, item, total, months, deposit=0, actor=None, today=None):
    from decimal import Decimal

    from .models import EquipmentPlan

    total, deposit = Decimal(total), Decimal(deposit or 0)
    if total <= 0 or not 1 <= int(months) <= 24 or deposit < 0 or deposit >= total:
        raise ValueError("Check the price, deposit and number of months (1 to 24)")
    today = today or timezone.localdate()
    ep = EquipmentPlan.objects.create(customer=customer, item=item[:80], total=total, deposit=deposit, months=int(months),
                                      paid=deposit, next_due=_add_month(today), created_by=actor)
    notify(customer, "equipment_plan",
           f"Your {ep.item} is on instalments: KSh {ep.monthly:,.0f} a month for {ep.months} months, "
           f"first due {ep.next_due:%d %b}. It's collected automatically from your Zynet wallet.")
    return ep


def collect_instalments(customer=None, today=None, force=False):
    """
    Daily, and after every payment: take due instalments from the wallet.
    `force` collects the next instalment even if not yet due (the customer chose to pay it now).
    If the wallet is short, the customer gets one reminder per due date.
    """
    from .models import EquipmentPlan
    from apps.customers.models import WalletEntry

    today = today or timezone.localdate()
    qs = EquipmentPlan.objects.filter(status=EquipmentPlan.Status.ACTIVE).select_related("customer")
    if customer is not None:
        qs = qs.filter(customer=customer)
    if not force:
        qs = qs.filter(next_due__lte=today)
    collected = 0
    for ep in qs:
        c = ep.customer
        c.refresh_from_db()
        amount = min(ep.monthly, ep.balance)
        if c.wallet_balance >= amount:
            with transaction.atomic():
                c.adjust_wallet(-amount, WalletEntry.Kind.EQUIPMENT, f"equipment:{ep.pk}")
                ep.paid += amount
                ep.next_due = _add_month(ep.next_due)  # paying early moves the next due date a month on
                if ep.balance <= 0:
                    ep.status = EquipmentPlan.Status.PAID
                ep.save()
            collected += 1
            notify(c, "equipment_paid",
                   f"Received KSh {amount:,.0f} for your {ep.item}. " +
                   ("It's fully paid. Asante!" if ep.status == EquipmentPlan.Status.PAID
                    else f"Balance KSh {ep.balance:,.0f}, next due {ep.next_due:%d %b}."),
                   dedupe_key=f"equip:{ep.pk}:{ep.paid}")
        elif ep.next_due <= today and ep.reminded_for != ep.next_due:
            ep.reminded_for = ep.next_due
            ep.save(update_fields=["reminded_for"])
            notify(c, "equipment_due",
                   f"Your {ep.item} instalment of KSh {amount:,.0f} is due. Pay to account {c.account_number} "
                   "or in the Zynet app and it's collected automatically.", dedupe_key=f"equipdue:{ep.pk}:{ep.next_due}")
    return collected
