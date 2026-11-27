"""
Network intelligence: coverage checks, outage detection and credits, Network Doctor, status page, usage.
"""
import math
from datetime import timedelta

from django.conf import settings
from django.db import connections, transaction
from django.utils import timezone

from apps.audit.models import audit
from apps.notifications.services import notify

from .models import Incident, LiveSession, Site, SiteMetric, UsageRecord

HEARTBEAT_TIMEOUT = timedelta(minutes=5)


# ---------- Coverage ----------

def haversine_km(lat1, lng1, lat2, lng2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def coverage_check(lat, lng):
    """
    Distance-based check against each tower's coverage radius. (Line-of-sight with elevation data
    is the Phase 2 upgrade; the answer format stays the same.)
    """
    best = None
    for site in Site.objects.filter(kind__in=["core", "tower"], latitude__isnull=False):
        d = haversine_km(float(lat), float(lng), float(site.latitude), float(site.longitude))
        if best is None or d < best[1]:
            best = (site, d)
    if not best:
        return {"covered": False, "message": "We're not live in your area yet. Pre-register and we'll build where demand is."}
    site, d = best
    covered = d <= float(site.coverage_radius_km)
    quality = "excellent" if d < float(site.coverage_radius_km) * 0.5 else "good"
    return {
        "covered": covered,
        "nearest_site": site.name,
        "distance_km": round(d, 2),
        "expected_quality": quality if covered else None,
        "message": (f"Great news! You're {d:.1f} km from our {site.name} tower. Expected signal: {quality}."
                    if covered else f"You're {d:.1f} km from our nearest tower, just outside coverage. Pre-register to bring Zynet to you."),
    }


# ---------- Outages ----------

def affected_customers(sites):
    from apps.customers.models import Customer

    return Customer.objects.filter(site__in=sites)


@transaction.atomic
def open_incident(sites, title, note="", auto=False, now=None):
    now = now or timezone.now()
    existing = Incident.objects.filter(status=Incident.Status.OPEN, sites__in=sites).first()
    if existing:
        return existing
    inc = Incident.objects.create(title=title, public_note=note, started_at=now, auto_detected=auto)
    inc.sites.set(sites)
    audit("incident.opened", f"incident:{inc.pk}", {"sites": [s.name for s in sites], "auto": auto})
    for c in affected_customers(sites):
        notify(c, "outage", f"Zynet: we know about an outage in your area ({title}). Our team is on it. "
                            f"Any downtime over an hour is credited back automatically.", dedupe_key=f"inc:{inc.pk}")
    return inc


@transaction.atomic
def resolve_incident(incident, now=None):
    """Close the incident and give affected customers their time back (rounded up to whole hours)."""
    from apps.billing.models import Subscription
    from apps.billing.services import sync_radius

    now = now or timezone.now()
    if incident.status == Incident.Status.RESOLVED:
        return incident
    incident.status, incident.resolved_at = Incident.Status.RESOLVED, now
    minutes = (now - incident.started_at).total_seconds() / 60
    from apps.staff.config import cfg

    hours = math.ceil(minutes / 60) if minutes >= cfg().outage_credit_minutes else 0
    incident.credited_hours = hours
    incident.save()
    sites = list(incident.sites.all())
    for c in affected_customers(sites):
        sub = Subscription.objects.filter(customer=c, status=Subscription.Status.ACTIVE).first()
        if sub and hours:
            sub.expires_at += timedelta(hours=hours)
            sub.save(update_fields=["expires_at", "updated_at"])
            sync_radius(sub)
        msg = "Zynet: service is restored in your area. Thank you for your patience."
        if sub and hours:
            msg += f" We've added {hours} free hour{'s' if hours > 1 else ''} to your plan."
        notify(c, "outage_resolved", msg, dedupe_key=f"inc-res:{incident.pk}")
    audit("incident.resolved", f"incident:{incident.pk}", {"credited_hours": hours})
    return incident


def record_heartbeat(site, stats, now=None):
    """Routers report in every minute (RouterOS scheduler + /tool fetch)."""
    now = now or timezone.now()
    was_offline = not site.is_online
    site.is_online, site.last_seen = True, now
    allowed = {"latency_ms", "obstruction_pct", "downlink_mbps", "uplink_mbps", "packet_loss_pct", "load_mbps",
               "battery_percent", "power_source", "uptime"}
    clean = {k: v for k, v in (stats or {}).items() if k in allowed}
    site.starlink_stats = {**site.starlink_stats, **clean}
    if "load_mbps" in clean:
        site.current_load_mbps = int(float(clean["load_mbps"]))
    if "battery_percent" in clean:
        site.battery_percent = int(float(clean["battery_percent"]))
    if "power_source" in clean:
        site.power_source = str(clean["power_source"])[:20]
    site.save()
    SiteMetric.objects.create(site=site, at=now, load_mbps=site.current_load_mbps,
                              latency_ms=_f(clean.get("latency_ms")), loss_pct=_f(clean.get("packet_loss_pct")))
    from apps.staff.alerts import raise_alert, resolve_alerts

    if was_offline:
        for inc in Incident.objects.filter(status=Incident.Status.OPEN, auto_detected=True, sites=site):
            resolve_incident(inc, now)
        resolve_alerts(f"site_offline:{site.pk}")
    if site.battery_percent is not None and site.battery_percent < 25 and site.power_source == "battery":
        audit("site.low_battery", site.name, {"battery": site.battery_percent})
        raise_alert("low_battery", f"{site.name} battery at {site.battery_percent}%", "critical",
                    "The site is running on battery. Send someone or restore power before it shuts down.", "/admin/noc",
                    f"battery:{site.pk}")
    if site.load_percent >= 90:
        raise_alert("site_busy", f"{site.name} is {site.load_percent}% busy", "warning",
                    "Customers may notice slower speeds at peak. Consider more capacity for this site.", "/admin/noc",
                    f"busy:{site.pk}:{now:%Y%m%d%H}")
    lat, loss = _f(clean.get("latency_ms")), _f(clean.get("packet_loss_pct"))
    if (lat and lat > 150) or (loss and loss > 5):
        raise_alert("poor_uplink", f"Poor internet link at {site.name}", "warning",
                    f"Latency {lat} ms, packet loss {loss}%. Check the uplink dish for obstructions or weather.",
                    "/admin/noc", f"uplink:{site.pk}:{now:%Y%m%d%H}")
    return site


def _f(v):
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def detect_offline_sites(now=None):
    """Runs every minute: a site silent for 5 minutes gets an automatic incident."""
    now = now or timezone.now()
    n = 0
    for site in Site.objects.filter(is_online=True, last_seen__lt=now - HEARTBEAT_TIMEOUT):
        site.is_online = False
        site.save(update_fields=["is_online"])
        SiteMetric.objects.create(site=site, at=now, load_mbps=0, online=False)
        open_incident([site], f"{site.name} is offline", auto=True, now=now)
        from apps.staff.alerts import raise_alert

        raise_alert("site_offline", f"{site.name} is offline", "critical",
                    f"No report from {site.name} for 5 minutes. {site.customers.count()} customers affected; they have been notified.",
                    "/admin/noc", f"site_offline:{site.pk}")
        n += 1
    return n


# ---------- Network Doctor ----------

def diagnose(customer, now=None):
    """
    One-tap health report. Each check returns ok / warn / fail and a plain sentence.
    If the fault is on Zynet's side, a support ticket is opened automatically.
    """
    from apps.billing.models import Subscription
    from apps.support.models import Ticket

    now = now or timezone.now()
    checks = []
    sub = Subscription.objects.filter(customer=customer).select_related("plan").first()

    if not sub or sub.status in (Subscription.Status.PENDING,):
        checks.append(("account", "fail", "You don't have an active plan yet. Choose a plan to get connected."))
    elif sub.status == Subscription.Status.PAUSED:
        checks.append(("account", "warn", "Your plan is paused. Resume it to get back online."))
    elif sub.status in (Subscription.Status.EXPIRED, Subscription.Status.SUSPENDED):
        checks.append(("account", "fail", "Your plan has expired. Renew to reconnect instantly."))
    elif sub.status == Subscription.Status.GRACE:
        checks.append(("account", "warn", "Your plan expired; you're in a short grace period. Renew soon."))
    else:
        checks.append(("account", "ok", f"Plan active ({sub.plan.download_mbps} Mbps) until {timezone.localtime(sub.expires_at):%a %d %b %H:%M}."))

    site = customer.site
    our_fault = False
    if site is None:
        checks.append(("tower", "warn", "Your connection isn't linked to a tower yet; a technician will confirm it."))
    else:
        if not site.is_online:
            checks.append(("tower", "fail", f"The {site.name} tower serving you is offline. Our team has been alerted."))
            our_fault = True
        elif site.load_percent >= 85:
            checks.append(("tower", "warn", f"The {site.name} tower is busy right now ({site.load_percent}% load). Speeds may dip at peak time."))
        else:
            checks.append(("tower", "ok", f"The {site.name} tower is healthy ({site.load_percent}% load)."))
        stats = site.starlink_stats or {}
        latency, loss = stats.get("latency_ms"), stats.get("packet_loss_pct")
        if latency is not None:
            bad = float(latency) > 120 or float(loss or 0) > 2
            checks.append(("uplink", "warn" if bad else "ok",
                           f"Internet link: {latency} ms latency, {loss or 0}% packet loss."
                           + (" This is higher than normal; we're watching it." if bad else "")))
        if Incident.objects.filter(status=Incident.Status.OPEN, sites=site).exists():
            checks.append(("incident", "fail", "There is an ongoing outage in your area. You'll get an SMS when it's fixed, plus credit for downtime."))
            our_fault = True

    if all(c[1] == "ok" for c in checks):
        verdict = ("Everything on Zynet's side looks good. If it's still slow, restart your router "
                   "and check how many devices are connected.")
    elif our_fault:
        verdict = "The problem is on our side, not yours. We've opened a ticket and will keep you updated."
    else:
        verdict = "We found something that needs your attention; see the red or amber items."

    ticket_id = None
    if our_fault:
        t = Ticket.objects.filter(customer=customer, category="no_internet", status__in=["open", "in_progress"]).first()
        if not t:
            t = Ticket.objects.create(customer=customer, category="no_internet", priority="high",
                                      description="Opened automatically by Network Doctor.",
                                      diagnosis={"checks": checks})
            from apps.staff.alerts import raise_alert

            raise_alert("network_fault_tickets", "Customers reporting no internet", "warning",
                        "Network Doctor found faults on Zynet's side and opened tickets.", "/admin/tickets", "doctor_faults")
        ticket_id = t.pk
    return {"checked_at": now, "checks": [{"name": n, "status": s, "message": m} for n, s, m in checks],
            "verdict": verdict, "ticket_id": ticket_id}


# ---------- Status page ----------

def public_status():
    sites = Site.objects.filter(is_public=True)
    incidents = Incident.objects.exclude(status=Incident.Status.RESOLVED).prefetch_related("sites")[:20]
    recent = Incident.objects.filter(status=Incident.Status.RESOLVED,
                                     resolved_at__gte=timezone.now() - timedelta(days=7)).prefetch_related("sites")[:20]

    def inc(i):
        return {"id": i.pk, "title": i.title, "note": i.public_note, "status": i.status, "severity": i.severity,
                "started_at": i.started_at, "resolved_at": i.resolved_at, "areas": [s.name for s in i.sites.all()],
                "credited_hours": i.credited_hours}

    all_ok = all(s.is_online for s in sites) and not incidents
    return {
        "overall": "operational" if all_ok else "degraded",
        "areas": [{"name": s.name, "kind": s.kind, "online": s.is_online, "load_percent": s.load_percent} for s in sites],
        "incidents": [inc(i) for i in incidents],
        "recent": [inc(i) for i in recent],
    }


# ---------- Usage ----------

def import_usage_from_radacct(day=None):
    """Aggregate FreeRADIUS accounting (radacct) into daily usage per customer."""
    from apps.billing.models import Subscription

    if "radius" not in settings.DATABASES:
        return 0
    day = day or timezone.localdate()
    with connections["radius"].cursor() as cur:
        cur.execute(
            "SELECT username, COALESCE(SUM(acctoutputoctets),0), COALESCE(SUM(acctinputoctets),0) FROM radacct "
            "WHERE DATE(acctstarttime) = %s GROUP BY username", [day])
        rows = cur.fetchall()
    subs = {s.pppoe_username: s.customer_id for s in Subscription.objects.all()}
    n = 0
    for username, down, up in rows:
        if username in subs:
            UsageRecord.objects.update_or_create(
                customer_id=subs[username], date=day,
                defaults={"download_mb": int(down) // 1_048_576, "upload_mb": int(up) // 1_048_576})
            n += 1
    return n


# ---------- Live sessions (who is online, how fast) ----------

def import_live_sessions(now=None):
    """Every minute: read open sessions from FreeRADIUS accounting and work out each one's current speed."""
    from apps.billing.models import Subscription

    if "radius" not in settings.DATABASES:
        return 0
    now = now or timezone.now()
    with connections["radius"].cursor() as cur:
        cur.execute("SELECT username, framedipaddress, callingstationid, acctstarttime, "
                    "COALESCE(acctoutputoctets,0), COALESCE(acctinputoctets,0) FROM radacct WHERE acctstoptime IS NULL")
        rows = cur.fetchall()
    subs = {s.pppoe_username: s for s in Subscription.objects.select_related("customer", "plan")}
    seen = set()
    for username, ip, mac, started, down, up in rows:
        seen.add(username)
        record_session_sample(username, int(down), int(up), now, ip=ip, mac=mac or "", started=started or now, sub=subs.get(username))
    LiveSession.objects.exclude(username__in=seen).delete()
    return len(seen)


def record_session_sample(username, bytes_down, bytes_up, now, ip=None, mac="", started=None, sub=None):
    s = LiveSession.objects.filter(username=username).first()
    if s and bytes_down >= s.bytes_down and now > s.updated_at:
        secs = (now - s.updated_at).total_seconds()
        s.rate_down_kbps = int((bytes_down - s.bytes_down) * 8 / 1000 / secs)
        s.rate_up_kbps = int((bytes_up - s.bytes_up) * 8 / 1000 / secs)
    elif not s:
        s = LiveSession(username=username, started_at=started or now, kind="pppoe" if sub else "hotspot")
    s.bytes_down, s.bytes_up, s.updated_at = bytes_down, bytes_up, now
    s.ip_address = ip or s.ip_address
    s.mac_address = (mac or s.mac_address)[:17]
    if sub:
        s.customer, s.site, s.plan_down_mbps = sub.customer, sub.customer.site, sub.plan.download_mbps
    s.save()
    return s


def noc_snapshot(hours=6):
    """Everything the live network page shows, in one call."""
    since = timezone.now() - timedelta(hours=hours)
    sites = list(Site.objects.all())
    metrics = {}
    for m in SiteMetric.objects.filter(at__gte=since).order_by("at"):
        metrics.setdefault(m.site_id, []).append(m)
    sessions = list(LiveSession.objects.select_related("customer", "site")[:500])
    return {
        "generated_at": timezone.now(),
        "totals": {
            "sites_online": sum(1 for s in sites if s.is_online), "sites_total": len(sites),
            "sessions": len(sessions),
            "home_online": sum(1 for x in sessions if x.kind == "pppoe"),
            "hotspot_online": sum(1 for x in sessions if x.kind == "hotspot"),
            "down_mbps": round(sum(x.rate_down_kbps for x in sessions) / 1000, 1),
            "up_mbps": round(sum(x.rate_up_kbps for x in sessions) / 1000, 1),
            "open_incidents": Incident.objects.exclude(status="resolved").count(),
        },
        "sites": [{
            "id": s.pk, "name": s.name, "kind": s.kind, "online": s.is_online, "last_seen": s.last_seen,
            "load_mbps": s.current_load_mbps, "capacity_mbps": s.capacity_mbps, "load_percent": s.load_percent,
            "latency_ms": (s.starlink_stats or {}).get("latency_ms"), "loss_pct": (s.starlink_stats or {}).get("packet_loss_pct"),
            "power": s.power_source, "battery": s.battery_percent, "customers": s.customers.count(),
            "online_now": sum(1 for x in sessions if x.site_id == s.pk),
            "history": [{"at": m.at, "load": m.load_mbps, "online": m.online} for m in metrics.get(s.pk, [])][-360:],
        } for s in sites],
        "sessions": [{
            "username": x.username, "kind": x.kind, "customer": x.customer and x.customer.full_name,
            "account": x.customer and x.customer.account_number, "site": x.site and x.site.name, "ip": x.ip_address,
            "since": x.started_at, "down_mbps": round(x.rate_down_kbps / 1000, 2), "up_mbps": round(x.rate_up_kbps / 1000, 2),
            "plan_mbps": x.plan_down_mbps, "data_gb": round((x.bytes_down + x.bytes_up) / 1e9, 2),
        } for x in sessions],
        "incidents": [{"id": i.pk, "title": i.title, "status": i.status, "started_at": i.started_at,
                       "sites": [s.name for s in i.sites.all()]}
                      for i in Incident.objects.exclude(status="resolved").prefetch_related("sites")[:20]],
    }
