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
    ("Hotspot 1 Hour", "hs-1h", 5, 2, "hour", 1, 10, True),
    ("Hotspot 1 Day", "hs-1d", 5, 2, "day", 1, 50, True),
    ("Hotspot 1 Week", "hs-1w", 5, 2, "week", 1, 250, True),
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
        self.stdout.write(self.style.SUCCESS(f"{len(PLANS)} plans ready"))
