"""Fill a development database with plans, sites and demo accounts so every app has something to show.
Never run this on production."""
from datetime import timedelta
import os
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
        import os

        # Safety: never fill a real system with demo logins by accident. Previews opt in with DEMO_DATA=1.
        if not settings.DEBUG and os.environ.get("DEMO_DATA") != "1":
            raise CommandError("seed_demo only runs with DJANGO_DEBUG=true or DEMO_DATA=1")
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
        InstallationJob.objects.get_or_create(customer=n, technician=tech, defaults=dict(status="assigned", plan=standard, site=tower,
                                              address=n.installation_address, latitude=n.latitude, longitude=n.longitude,
                                              scheduled_for=timezone.now() + timedelta(hours=3)))
        Coupon.objects.get_or_create(code="KARIBU20", defaults={"kind": "percent", "value": 20, "description": "20% off your first month",
                                                                "first_payment_only": True})
        Coupon.objects.get_or_create(code="STORM1DAY", defaults={"kind": "free_hours", "value": 24, "description": "A free day on us"})
        # Live network picture: 6 hours of traffic per site, people online now, a few alerts and demand.
        import math
        import random

        from apps.network.models import CoverageRequest, LiveSession, SiteMetric
        from apps.staff.alerts import raise_alert

        rnd = random.Random(7)
        now = timezone.now()
        if not SiteMetric.objects.exists():
            for site, base in ((core, 95), (tower, 150)):
                for i in range(360):
                    at = now - timedelta(minutes=360 - i)
                    wave = 0.55 + 0.45 * math.sin((at.hour + at.minute / 60 - 15) / 24 * 2 * math.pi)
                    SiteMetric.objects.create(site=site, at=at, load_mbps=round(base * wave + rnd.uniform(-8, 8), 1),
                                              latency_ms=round(38 + rnd.uniform(-6, 14), 1), loss_pct=round(rnd.uniform(0, 0.8), 2))
        names = ["Amina Wanjiru", "Peter Kamau", "Faith Njeri", "John Otieno", "Mary Akinyi", "David Kiprop", "Grace Muthoni", "Samuel Ouma"]
        home_plans = list(Plan.objects.filter(is_hotspot=False, duration="month"))
        for i, nm in enumerate(names):
            ph = f"2547120001{i + 10:02d}"
            u = user(ph, "customer", phone=ph)
            cust, created = Customer.objects.get_or_create(user=u, defaults=dict(full_name=nm, phone=ph, site=tower if i % 2 else core,
                                                                                installation_address="Kitengela"))
            if created:
                plan = home_plans[i % len(home_plans)]
                cust.adjust_wallet(plan.price, "payment", "demo")
                sub = purchase_period(cust, plan, now=now - timedelta(days=rnd.randint(1, 25)))
                if i < 7:
                    LiveSession.objects.update_or_create(username=sub.pppoe_username, defaults=dict(
                        customer=cust, site=cust.site, kind="pppoe", ip_address=f"100.64.0.{20 + i}", started_at=now - timedelta(hours=rnd.randint(1, 30)),
                        updated_at=now, bytes_down=rnd.randint(2, 40) * 10**9, bytes_up=rnd.randint(1, 5) * 10**9,
                        rate_down_kbps=int(plan.download_mbps * 1000 * rnd.uniform(0.05, 0.95)), rate_up_kbps=int(plan.upload_mbps * 1000 * rnd.uniform(0.05, 0.6)),
                        plan_down_mbps=plan.download_mbps))
        for i in range(4):
            LiveSession.objects.update_or_create(username=f"HS{i}DEMO{i}X", defaults=dict(
                kind="hotspot", site=core, ip_address=f"10.30.0.{40 + i}", started_at=now - timedelta(minutes=rnd.randint(5, 90)), updated_at=now,
                bytes_down=rnd.randint(50, 600) * 10**6, bytes_up=rnd.randint(5, 60) * 10**6, rate_down_kbps=rnd.randint(300, 4500),
                rate_up_kbps=rnd.randint(50, 900), plan_down_mbps=5))
        raise_alert("site_busy", "Kitengela East Tower is 86% busy", "warning",
                    "Customers may notice slower speeds at peak. Consider more capacity for this site.", "/admin/noc", "demo-busy")
        raise_alert("payment_unmatched", "Payments need matching", "warning",
                    "KSh 1,500 from J WANJIKU (ref 'internet') couldn't be matched to a customer.", "/admin/payments?status=unmatched", "payment_unmatched")
        if not CoverageRequest.objects.exists():
            for i in range(14):
                CoverageRequest.objects.create(name=f"Resident {i + 1}", phone=f"2547220000{i:02d}", area="Isinya" if i < 9 else "Kajiado town",
                                               latitude=-1.6700 + rnd.uniform(-0.004, 0.004) if i < 9 else -1.8500,
                                               longitude=36.8380 + rnd.uniform(-0.004, 0.004) if i < 9 else 36.7800,
                                               wants="home" if i % 3 else "hotspot")
        # Agent book of business, job pool, a sponsor and an instalment plan.
        from apps.agents.models import AgentSale
        from apps.billing.models import EquipmentPlan
        from apps.billing.services import create_equipment_plan
        from apps.hotspot.models import Sponsorship

        agent = Agent.objects.get(user=agent_user)
        if not agent.sales.exists():
            demo_customers = list(Customer.objects.filter(full_name__in=names[:5]))
            for d in range(14):
                for k in range(rnd.randint(2, 6)):
                    amt = rnd.choice([10, 20, 50, 50, 100])
                    s_ = AgentSale.objects.create(agent=agent, kind="voucher", amount=amt, commission=Decimal(amt) * Decimal("0.05"))
                    AgentSale.objects.filter(pk=s_.pk).update(at=now - timedelta(days=d, hours=rnd.randint(0, 10)))
            for i, dc in enumerate(demo_customers):
                s_ = AgentSale.objects.create(agent=agent, kind="renewal" if i % 2 else "registration", amount=0 if i % 2 == 0 else 1500,
                                              commission=0 if i % 2 == 0 else Decimal("75"), reference=dc.account_number)
                AgentSale.objects.filter(pk=s_.pk).update(at=now - timedelta(days=i * 2))
            agent.commission_earned = sum((x.commission for x in agent.sales.all()), Decimal(0))
            agent.save(update_fields=["commission_earned"])
        if not InstallationJob.objects.filter(technician__isnull=True).exists():
            for i, nm in enumerate(["Lucy Wambui", "Hassan Ali"]):
                ph = f"25471300000{i}"
                pc, _ = Customer.objects.get_or_create(user=user(ph, "customer", phone=ph), defaults=dict(
                    full_name=nm, phone=ph, installation_address=["Milimani estate, House 4", "Noonkopir, near the church"][i],
                    latitude=-1.475 - i * 0.01, longitude=36.96 + i * 0.01))
                InstallationJob.objects.create(customer=pc, kind="install" if i == 0 else "repair", plan=standard, site=tower,
                                               address=pc.installation_address, latitude=pc.latitude, longitude=pc.longitude,
                                               scheduled_for=now + timedelta(days=i + 1))
            done = InstallationJob.objects.create(customer=c, technician=tech, status="done", plan=standard, site=tower,
                                                  address=c.installation_address, signal_dbm=-58, ccq_percent=96)
            InstallationJob.objects.filter(pk=done.pk).update(completed_at=now - timedelta(days=1))
        if not Sponsorship.objects.exists():
            free = Plan.objects.filter(is_hotspot=True).order_by("price").first()
            sp = Sponsorship.objects.create(name="Kitengela Hardware", message="Cement, iron sheets and paint at wholesale prices. Open daily 7am to 7pm.",
                                            plan=free, max_claims=300, claims=87, views=412, starts_on=timezone.localdate() - timedelta(days=5),
                                            ends_on=timezone.localdate() + timedelta(days=25))
        if not EquipmentPlan.objects.exists():
            ep = create_equipment_plan(c, "Wi-Fi 6 router", 6000, 4, deposit=1000)
            ep.paid = Decimal("2250")
            ep.save(update_fields=["paid"])
        # One login that opens every portal (admin, technician, agent, customer) for showing the system.
        demo_user = os.environ.get("DEMO_LOGIN_USERNAME", "username")
        demo_pass = os.environ.get("DEMO_LOGIN_PASSWORD", "password")
        mu, created = User.objects.get_or_create(username=demo_user, defaults={"role": "owner", "is_staff": True,
                                                                              "first_name": "Demo", "last_name": "Owner",
                                                                              "phone": "254712999999"})
        mu.set_password(demo_pass)
        mu.role = "owner"
        mu.save()
        Agent.objects.get_or_create(user=mu, defaults={"business_name": "Zynet Demo Shop", "location": "Kitengela",
                                                       "float_balance": Decimal("10000")})
        mc, mc_new = Customer.objects.get_or_create(user=mu, defaults=dict(full_name="Demo Customer", phone="254712999999", site=tower,
                                                                         installation_address="Kitengela, Milimani"))
        if mc_new:
            mc.adjust_wallet(2500, "payment", "demo")
            purchase_period(mc, standard, now=now - timedelta(days=12))
            for i in range(30):
                UsageRecord.objects.update_or_create(customer=mc, date=timezone.localdate() - timedelta(days=i),
                                                     defaults={"download_mb": 1800 + (i * 311) % 3500, "upload_mb": 200 + (i * 41) % 400, "peak_hour": 20})
            create_equipment_plan(mc, "Outdoor unit", 4500, 3, deposit=1500)
            InstallationJob.objects.create(customer=n, technician=mu, status="assigned", plan=standard, site=tower,
                                           address=n.installation_address, latitude=n.latitude, longitude=n.longitude,
                                           scheduled_for=now + timedelta(hours=2), kind="repair", notes="Customer reports slow evenings")
            for i, dc in enumerate(Customer.objects.filter(full_name__in=names[:3])):
                AgentSale.objects.create(agent=mu.agent, kind="renewal", amount=1500, commission=Decimal("75"), reference=dc.account_number)
            for amt in (50, 20, 100, 10):
                AgentSale.objects.create(agent=mu.agent, kind="voucher", amount=amt, commission=Decimal(amt) * Decimal("0.05"))
        from apps.payments.models import PaymentClaim
        from apps.hotspot.models import Voucher
        from apps.hotspot.services import create_voucher

        if not PaymentClaim.objects.exists():
            for i, dc in enumerate(Customer.objects.filter(full_name__in=names[1:3])):
                PaymentClaim.objects.create(customer=dc, provider="bank", txn_id=f"FT26331{i}8K{i}Q", amount=Decimal("2000"))
        if not Voucher.objects.exists():
            hs_plans = list(Plan.objects.filter(is_hotspot=True).order_by("price")[:4])
            for i in range(12):
                pl = hs_plans[i % len(hs_plans)]
                v, _ = create_voucher(pl, buyer_phone=f"2547110000{i:02d}", sold_via=["mpesa", "agent", "sponsored", "mpesa"][i % 4])
                if i < 7:
                    v.status, v.activated_at, v.expires_at = "active", now - timedelta(minutes=20 + i * 7), now + timedelta(hours=pl.hours)
                    v.mac_address = f"5C:CF:7F:{i:02X}:1A:{(i * 17) % 256:02X}"
                    v.used_mb = int((pl.data_cap_mb or 500) * (0.1 + i * 0.12))
                    v.save()
        # Customer router health: a realistic mix so the monitoring page and alerts have something to show.
        from apps.network.health import _escalate, check_customer_links
        from apps.network.models import CustomerLink
        from apps.staff.config import cfg as _cfg

        msub = getattr(mc, "subscription", None)
        if msub:
            LiveSession.objects.update_or_create(username=msub.pppoe_username, defaults=dict(
                customer=mc, site=tower, kind="pppoe", ip_address="100.64.0.40", started_at=now - timedelta(hours=9), updated_at=now,
                bytes_down=14 * 10**9, bytes_up=2 * 10**9, rate_down_kbps=12400, rate_up_kbps=1900, plan_down_mbps=msub.plan.download_mbps))
        if not CustomerLink.objects.filter(status__in=["offline", "unstable", "weak"]).exists():
            check_customer_links(now)
            links = list(CustomerLink.objects.select_related("customer").filter(status="online").exclude(customer=mc).order_by("customer__full_name"))
            if len(links) >= 2:
                unstable, weak = links[0], links[1]
                unstable.reconnects = [(now - timedelta(minutes=m)).isoformat() for m in (52, 41, 30, 17, 6)]
                unstable.status, unstable.status_since = "unstable", now - timedelta(minutes=40)
                unstable.save()
                weak.signal_dbm, weak.ccq_percent, weak.signal_at = -79, 61, now
                weak.status, weak.status_since = "weak", now - timedelta(hours=3)
                weak.save()
                raise_alert("customer_unstable", f"{unstable.customer.full_name}'s connection keeps dropping", "warning",
                            f"5 reconnections in the last hour ({unstable.customer.account_number}). Often power, a loose cable or a failing router.",
                            f"/admin/customers/{unstable.customer_id}", f"cust_unstable:{unstable.customer_id}")
                raise_alert("customer_weak", f"Weak signal at {weak.customer.full_name}", "info",
                            f"Outdoor unit signal -79 dBm ({weak.customer.account_number}). Re-aligning the antenna usually fixes it.",
                            f"/admin/customers/{weak.customer_id}", f"cust_weak:{weak.customer_id}")
            for cust, mins in ((Customer.objects.filter(full_name="Samuel Ouma").first(), 50), (c, 190)):
                if cust is None or not hasattr(cust, "subscription"):
                    continue
                LiveSession.objects.filter(customer=cust).delete()
                link, _ = CustomerLink.objects.get_or_create(customer=cust)
                link.status, link.status_since, link.last_seen = "offline", now - timedelta(minutes=mins), now - timedelta(minutes=mins)
                _escalate(link, cust, now, _cfg())
                link.save()
            for l in CustomerLink.objects.filter(status="online"):
                l.signal_dbm, l.ccq_percent, l.signal_at = -55 - (l.pk * 3) % 14, 88 + l.pk % 10, now
                l.save(update_fields=["signal_dbm", "ccq_percent", "signal_at"])
        self.stdout.write(self.style.SUCCESS(f"Demo login for every portal: {demo_user} / {demo_pass}"))
        self.stdout.write(self.style.SUCCESS(
            f"Demo ready. Password for every demo login: {DEMO_PASSWORD}\n"
            "  Customer app: phone 0712000001 | Staff: owner / support / tech | Agent: agent"))
