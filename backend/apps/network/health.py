"""
Customer router monitoring. Every few minutes, for every home customer with paid-up internet:
  online      their router has a live session (from RADIUS accounting)
  unstable    it keeps dropping and reconnecting (power, cable or router fault)
  weak        the tower reports a weak signal from their outdoor unit (alignment, obstruction)
  offline     no session; after a while the customer gets an SMS, staff get an alert, then a repair job opens
  tower_down  their tower is offline: covered by the tower alert, so customers aren't flagged one by one
Several customers on one working tower dropping at once raises a single "sector" alert instead.
"""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.audit.models import audit
from apps.notifications.services import notify

from .models import CustomerLink, LiveSession, Site

FRESH = timedelta(minutes=10)


def _cfg():
    from apps.staff.config import cfg

    return cfg()


def _set(link, status, now):
    if link.status != status:
        link.status, link.status_since = status, now
        return True
    return False


def check_customer_links(now=None):
    from apps.billing.models import Subscription
    from apps.staff.alerts import raise_alert, resolve_alerts

    now = now or timezone.now()
    c = _cfg()
    subs = (Subscription.objects.filter(status__in=["active", "grace"]).select_related("customer", "customer__site", "plan"))
    sessions = {}
    for s in LiveSession.objects.filter(kind="pppoe", customer__isnull=False, updated_at__gte=now - FRESH):
        sessions[s.customer_id] = s
    went_offline = {}
    counts = {}
    for sub in subs:
        cust = sub.customer
        link, _ = CustomerLink.objects.get_or_create(customer=cust)
        s = sessions.get(cust.pk)
        site = cust.site
        changed = False
        if s:
            link.last_seen = now
            if link.session_start and s.started_at and s.started_at > link.session_start:
                link.reconnects = [t for t in link.reconnects if t >= (now - timedelta(hours=24)).isoformat()] + [now.isoformat()]
            link.session_start = s.started_at
            if s.mac_address and not link.cpe_mac:
                link.cpe_mac = s.mac_address
            recent = [t for t in link.reconnects if t >= (now - timedelta(hours=1)).isoformat()]
            weak = link.signal_dbm is not None and link.signal_at and link.signal_at >= now - timedelta(hours=6) and link.signal_dbm <= c.weak_signal_dbm
            new = "unstable" if len(recent) >= c.unstable_reconnects else "weak" if weak else "online"
            was_down = link.status in ("offline", "tower_down")
            changed = _set(link, new, now)
            if was_down:
                resolve_alerts(f"cust_offline:{cust.pk}")
                link.customer_told = False
            if new == "unstable" and changed:
                raise_alert("customer_unstable", f"{cust.full_name}'s connection keeps dropping", "warning",
                            f"{len(recent)} reconnections in the last hour ({cust.account_number}). Often power, a loose cable or a failing router.",
                            f"/admin/customers/{cust.pk}", f"cust_unstable:{cust.pk}")
            if new == "weak" and changed:
                raise_alert("customer_weak", f"Weak signal at {cust.full_name}", "info",
                            f"Outdoor unit signal {link.signal_dbm} dBm ({cust.account_number}). Re-aligning the antenna usually fixes it.",
                            f"/admin/customers/{cust.pk}", f"cust_weak:{cust.pk}")
            if new == "online":
                resolve_alerts(f"cust_unstable:{cust.pk}")
                resolve_alerts(f"cust_weak:{cust.pk}")
        elif site is not None and not site.is_online:
            _set(link, "tower_down", now)
        elif link.last_seen is None:
            _set(link, "never", now)
        else:
            if _set(link, "offline", now):
                went_offline.setdefault(site.pk if site else 0, []).append(cust)
            _escalate(link, cust, now, c)
        counts[link.status] = counts.get(link.status, 0) + 1
        link.save()

    # Several customers on one working tower dropping in the same check: likely a sector/AP or power problem.
    for site_id, custs in went_offline.items():
        if site_id and len(custs) >= 3:
            site = Site.objects.filter(pk=site_id).first()
            raise_alert("sector_drop", f"{len(custs)} customers at {site.name} went offline together", "critical",
                        "The tower is still reporting, so check the sector antenna or access point serving them: "
                        + ", ".join(x.full_name for x in custs[:6]) + ("…" if len(custs) > 6 else ""),
                        "/admin/routers?status=offline", f"sector_drop:{site_id}:{now:%Y%m%d%H}")
    return counts


def _escalate(link, cust, now, c):
    """Offline long enough: tell the customer once, alert staff, then open a repair job."""
    from apps.staff.alerts import raise_alert

    down_for = now - (link.status_since or now)
    if c.offline_alert_minutes and down_for >= timedelta(minutes=c.offline_alert_minutes):
        raise_alert("customer_offline", f"{cust.full_name} is offline", "warning",
                    f"No connection from {cust.account_number} for {int(down_for.total_seconds() // 60)} minutes although their internet is paid.",
                    f"/admin/customers/{cust.pk}", f"cust_offline:{cust.pk}")
        if not link.customer_told:
            link.customer_told = True
            notify(cust, "router_offline",
                   "Zynet: we can't see your router online. Please check it has power and the cables are firmly in, "
                   "then switch it off and on. Still down? Reply or open Help in the Zynet app.",
                   dedupe_key=f"offline:{cust.pk}:{link.status_since:%Y%m%d%H%M}")
    if c.offline_job_minutes and down_for >= timedelta(minutes=c.offline_job_minutes) and not _open_job(link):
        _open_repair(link, cust, now, down_for)


def _open_job(link):
    return link.job_opened_id and link.job_opened and link.job_opened.status not in ("done", "cancelled")


@transaction.atomic
def _open_repair(link, cust, now, down_for):
    from apps.operations.models import InstallationJob
    from apps.operations.services import auto_assign

    existing = InstallationJob.objects.filter(customer=cust, kind="repair").exclude(status__in=["done", "cancelled"]).first()
    job = existing or InstallationJob.objects.create(
        customer=cust, kind="repair", site=cust.site, address=cust.installation_address,
        latitude=cust.latitude, longitude=cust.longitude, scheduled_for=now + timedelta(hours=2),
        notes=f"Automatic: router offline for {int(down_for.total_seconds() // 3600)}h+ while internet is paid. "
              "Check power, cables, the outdoor unit and alignment.")
    link.job_opened = job
    if not existing:
        auto_assign(job)
        audit("network.auto_repair_job", cust.account_number, {"job": job.pk})
        notify(cust, "repair_booked", "Zynet: your router has been offline for a while, so we've booked a technician to check it. "
                                      "They'll call before coming.", dedupe_key=f"autojob:{job.pk}")


def record_cpe_signals(site, rows, now=None):
    """
    A tower access point reports the outdoor units connected to it: [{mac, signal, ccq}].
    Each is matched to a customer by the outdoor unit's MAC (from the device list or their PPPoE session).
    """
    from apps.operations.models import Device

    now = now or timezone.now()
    n = 0
    for r in rows[:500]:
        mac = str(r.get("mac", "")).upper().replace("-", ":")[:17]
        if not mac:
            continue
        link = CustomerLink.objects.filter(cpe_mac=mac).first()
        if not link:
            dev = Device.objects.filter(mac_address__iexact=mac, customer__isnull=False).first()
            if not dev:
                continue
            link, _ = CustomerLink.objects.get_or_create(customer=dev.customer)
            link.cpe_mac = mac
        try:
            link.signal_dbm = int(float(str(r.get("signal", "")).split("@")[0]))
        except ValueError:
            continue
        try:
            link.ccq_percent = max(0, min(100, int(float(r.get("ccq") or 0)))) or None
        except ValueError:
            pass
        link.signal_at = now
        link.save(update_fields=["signal_dbm", "ccq_percent", "signal_at", "cpe_mac", "updated_at"])
        n += 1
    return n


def links_snapshot(status=None, site=None, q=""):
    from django.db.models import Q

    now = timezone.now()
    qs = CustomerLink.objects.select_related("customer", "customer__site", "customer__subscription__plan", "job_opened")
    qs = qs.filter(customer__subscription__status__in=["active", "grace"])
    summary = {k: 0 for k, _ in CustomerLink.Status.choices}
    for st in qs.values_list("status", flat=True):
        summary[st] = summary.get(st, 0) + 1
    if status == "attention":
        qs = qs.filter(status__in=["unstable", "weak"])
    elif status:
        qs = qs.filter(status=status)
    if site:
        qs = qs.filter(customer__site_id=site)
    if q:
        qs = qs.filter(Q(customer__full_name__icontains=q) | Q(customer__account_number__icontains=q) | Q(customer__phone__icontains=q))
    order = {"offline": 0, "unstable": 1, "weak": 2, "tower_down": 3, "never": 4, "online": 5}
    rows = sorted(qs[:1000], key=lambda l: (order.get(l.status, 9), -(l.status_since.timestamp() if l.status_since else 0)))
    day = (now - timedelta(hours=24)).isoformat()
    from apps.operations.models import InstallationJob

    open_jobs = dict(InstallationJob.objects.filter(kind="repair", customer_id__in=[l.customer_id for l in rows])
                     .exclude(status__in=["done", "cancelled"]).values_list("customer_id", "id"))
    return {"summary": summary, "checked_at": now, "links": [{
        "customer_id": l.customer_id, "name": l.customer.full_name, "account": l.customer.account_number, "phone": l.customer.phone,
        "site": l.customer.site and l.customer.site.name, "plan": l.customer.subscription.plan.name,
        "status": l.status, "status_label": l.get_status_display(), "since": l.status_since, "last_seen": l.last_seen,
        "reconnects_24h": len([t for t in l.reconnects if t >= day]),
        "signal_dbm": l.signal_dbm, "ccq": l.ccq_percent, "signal_at": l.signal_at,
        "job": open_jobs.get(l.customer_id),
        "customer_told": l.customer_told,
    } for l in rows]}
