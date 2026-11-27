"""
Demo only (DEMO_DATA=1): keeps a preview with no real routers looking alive. Every minute the demo towers "report in"
with realistic traffic and the demo customers' sessions move, so live pages, charts and router monitoring behave
as they will on the real network. Never runs on a real system.
"""
import math
import os
import random

from django.utils import timezone

from .models import LiveSession, Site
from .services import record_heartbeat


def demo_tick(now=None):
    if os.environ.get("DEMO_DATA") != "1":
        return 0
    now = now or timezone.now()
    wave = 0.55 + 0.45 * math.sin((timezone.localtime(now).hour + timezone.localtime(now).minute / 60 - 15) / 24 * 2 * math.pi)
    for site in Site.objects.all():
        if site.name.lower().startswith("market"):
            continue  # one hotspot site stays quiet so the "no reports yet" state is visible
        record_heartbeat(site, {"latency_ms": round(38 + random.uniform(-6, 14), 1), "packet_loss_pct": round(random.uniform(0, 0.8), 2),
                                "load_mbps": round(site.capacity_mbps * 0.5 * wave + random.uniform(-8, 8), 1),
                                "battery_percent": site.battery_percent or None}, now=now)
    n = 0
    for s in LiveSession.objects.all():
        cap = max(1, s.plan_down_mbps) * 1000
        s.rate_down_kbps = int(cap * random.uniform(0.03, 0.9))
        s.rate_up_kbps = int(s.rate_down_kbps * random.uniform(0.08, 0.3))
        s.bytes_down += s.rate_down_kbps * 60 * 125
        s.bytes_up += s.rate_up_kbps * 60 * 125
        s.updated_at = now
        s.save(update_fields=["rate_down_kbps", "rate_up_kbps", "bytes_down", "bytes_up", "updated_at"])
        n += 1
    return n
