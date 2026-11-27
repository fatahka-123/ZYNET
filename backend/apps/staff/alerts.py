"""
raise_alert() is called by the rest of the system whenever something needs attention.
- The same problem (same dedupe key) while still open bumps a counter instead of making noise.
- Critical (and, if chosen, warning) alerts are sent to the admins by SMS and email.
"""
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

log = logging.getLogger(__name__)
RANK = {"info": 0, "warning": 1, "critical": 2}


def raise_alert(kind, title, severity="warning", detail="", link="", dedupe_key=""):
    from .models import Alert

    key = dedupe_key or f"{kind}:{title}"
    existing = Alert.objects.filter(dedupe_key=key).exclude(status=Alert.Status.RESOLVED).first()
    if existing:
        existing.count += 1
        if RANK[severity] > RANK[existing.severity]:
            existing.severity = severity
        existing.detail = detail or existing.detail
        existing.save()
        return existing
    alert = Alert.objects.create(kind=kind, title=title[:160], severity=severity, detail=detail, link=link, dedupe_key=key)
    _deliver(alert)
    return alert


def resolve_alerts(dedupe_key):
    from .models import Alert

    return Alert.objects.filter(dedupe_key=dedupe_key).exclude(status=Alert.Status.RESOLVED).update(
        status=Alert.Status.RESOLVED, resolved_at=timezone.now())


def _deliver(alert):
    from apps.accounts.models import User
    from apps.notifications.services import _sms_backend

    from .config import cfg

    c = cfg()
    if RANK[alert.severity] < RANK.get(c.alert_min_severity, 2):
        return
    phones = [p.strip() for p in c.alert_phones.split(",") if p.strip()] or list(
        User.objects.filter(role__in=["owner", "admin"], is_active=True).exclude(phone=None).values_list("phone", flat=True))
    text = f"Zynet alert ({alert.severity}): {alert.title}"
    for phone in phones[:10]:
        try:
            _sms_backend().send(phone, text[:300])
        except Exception:
            log.exception("Alert SMS failed")
    emails = [e.strip() for e in c.alert_emails.split(",") if e.strip()] or list(
        User.objects.filter(role__in=["owner", "admin"], is_active=True).exclude(email="").values_list("email", flat=True))
    if emails:
        send_mail(f"[Zynet] {alert.title}", f"{alert.title}\n\n{alert.detail}\n\nOpen the admin dashboard: Alerts.",
                  settings.DEFAULT_FROM_EMAIL, emails[:10], fail_silently=True)
