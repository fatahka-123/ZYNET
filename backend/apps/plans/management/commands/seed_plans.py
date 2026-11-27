from django.core.management.base import BaseCommand

from apps.plans.models import Plan

PLANS = [
    # name, code, down, up, duration, count, price, hotspot
    ("Basic Daily", "basic-day", 10, 3, "day", 1, 100, False),
    ("Basic Weekly", "basic-week", 10, 3, "week", 1, 450, False),
    ("Basic", "basic-month", 10, 3, "month", 1, 1500, False),
    ("Standard", "standard-month", 20, 5, "month", 1, 2000, False),
    ("Premium", "premium-month", 40, 10, "month", 1, 2500, False),
    ("Ultra", "ultra-month", 60, 15, "month", 1, 3500, False),
]

# Hotspot data packages (illustrative prices): name, code, Mbps, hours, price, data MB
HOTSPOT = [
    ("Quick 10", "hs-10", 2, 1, 10, 100),
    ("Kawaida 20", "hs-20", 3, 3, 20, 250),
    ("Siku 50", "hs-50", 5, 24, 50, 1024),
    ("Siku Tatu 100", "hs-100", 5, 72, 100, 2560),
    ("Wiki 250", "hs-250", 8, 168, 250, 7168),
    ("Mwezi 800", "hs-800", 10, 720, 800, 25600),
]


class Command(BaseCommand):
    help = "Create the example plans (illustrative prices; edit them in the admin)."

    def handle(self, *args, **opts):
        for i, (name, code, down, up, dur, count, price, hs) in enumerate(PLANS):
            Plan.objects.update_or_create(
                code=code,
                defaults=dict(name=name, download_mbps=down, upload_mbps=up, duration=dur,
                              duration_count=count, price=price, is_hotspot=hs, sort_order=i),
            )
        for i, (name, code, mbps, hours, price, data_mb) in enumerate(HOTSPOT):
            Plan.objects.update_or_create(
                code=code,
                defaults=dict(name=name, download_mbps=mbps, upload_mbps=max(1, mbps // 2), duration="hour",
                              duration_count=hours, price=price, data_cap_mb=data_mb, is_hotspot=True, sort_order=100 + i),
            )
        Plan.objects.filter(code__in=["hs-1h", "hs-1d", "hs-1w"]).update(is_active=False)
        self.stdout.write(self.style.SUCCESS(f"{len(PLANS) + len(HOTSPOT)} plans ready"))
