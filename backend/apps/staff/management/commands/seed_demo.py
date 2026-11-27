"""Fill a development database with plans, sites and demo accounts so every app has something to show.
Never run this on production."""
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.accounts.models import User
from apps.agents.models import Agent
from apps.billing.services import get_or_create_subscription, purchase_period
from apps.customers.models import Customer
from apps.hotspot.models import Coupon
from apps.network.models import Site, UsageRecord
from apps.operations.models import Device, InstallationJob
from apps.plans.models import Plan
from apps.support.models import Ticket

DEMO_PASSWORD = "Zynet-Demo-2026"


class Command(BaseCommand):
    help = "Create demo data (development only)."

    def handle(self, *args, **opts):
        if not settings.DEBUG:
            raise CommandError("seed_demo only runs with DJANGO_DEBUG=true")
        call_command("seed_plans")
        core, _ = Site.objects.get_or_create(name="Zynet Core", defaults=dict(kind="core", latitude=-1.4740, longitude=36.9600,
                                              coverage_radius_km=4, capacity_mbps=250, current_load_mbps=95, last_seen=timezone.now(),
                                              starlink_stats={"latency_ms": 38, "packet_loss_pct": 0.2}))
        tower, _ = Site.objects.get_or_create(name="Kitengela East Tower", defaults=dict(kind="tower", latitude=-1.4870, longitude=36.9800,
                                               coverage_radius_km=3, capacity_mbps=200, current_load_mbps=172, power_source="solar",
                                               battery_percent=86, last_seen=timezone.now()))
        Site.objects.get_or_create(name="Market Hotspot", defaults=dict(kind="hotspot", latitude=-1.4760, longitude=36.9620,
                                                                        last_seen=timezone.now()))

        def user(username, role, phone=None, **kw):
            u, created = User.objects.get_or_create(username=username, defaults={"role": role, "phone": phone, **kw})
            if created:
                u.set_password(DEMO_PASSWORD)
                u.save()
            return u

        user("owner", "owner", is_staff=True, is_superuser=True, first_name="Zynet", last_name="Owner")
        user("support", "support", first_name="Faith")
        tech = user("tech", "technician", first_name="Kevin")
        agent_user = user("agent", "agent", first_name="Mama Njeri")
        Agent.objects.get_or_create(user=agent_user, defaults={"business_name": "Mama Njeri Shop", "location": "Kitengela Market",
                                                               "float_balance": Decimal("5000")})

        cu = user("254712000001", "customer", phone="254712000001")
        c, _ = Customer.objects.get_or_create(user=cu, defaults=dict(full_name="Amina Wanjiru", phone="254712000001", site=tower,
                                                                    installation_address="Kitengela, near the market"))
        standard = Plan.objects.get(code="standard-month")
        if not c.wallet_entries.exists():
            c.adjust_wallet(4000, "payment", "demo")
            purchase_period(c, standard, now=timezone.now() - timedelta(days=28))
            purchase_period(c, standard, now=timezone.now() - timedelta(days=28))
        for i in range(30):
            UsageRecord.objects.update_or_create(customer=c, date=timezone.localdate() - timedelta(days=i),
                                                 defaults={"download_mb": 2500 + (i * 397) % 4000, "upload_mb": 300 + (i * 53) % 500, "peak_hour": 21})
        Ticket.objects.get_or_create(customer=c, category="slow", defaults={"description": "Evenings are slow on video calls."})

        nu = user("254712000002", "customer", phone="254712000002")
        n, _ = Customer.objects.get_or_create(user=nu, defaults=dict(full_name="Brian Otieno", phone="254712000002",
                                                                    installation_address="Kitengela East, Plot 12",
                                                                    latitude=-1.4890, longitude=36.9810, preferred_plan=standard))
        get_or_create_subscription(n, standard)
        Device.objects.get_or_create(serial="ZN-CPE-0001", defaults={"kind": "cpe", "model": "MikroTik SXTsq 5 ax"})
        InstallationJob.objects.get_or_create(customer=n, defaults=dict(technician=tech, status="assigned", plan=standard, site=tower,
                                              address=n.installation_address, latitude=n.latitude, longitude=n.longitude,
                                              scheduled_for=timezone.now() + timedelta(hours=3)))
        Coupon.objects.get_or_create(code="KARIBU20", defaults={"kind": "percent", "value": 20, "description": "20% off your first month",
                                                                "first_payment_only": True})
        Coupon.objects.get_or_create(code="STORM1DAY", defaults={"kind": "free_hours", "value": 24, "description": "A free day on us"})
        self.stdout.write(self.style.SUCCESS(
            f"Demo ready. Password for every demo login: {DEMO_PASSWORD}\n"
            "  Customer app: phone 0712000001 | Staff: owner / support / tech | Agent: agent"))
