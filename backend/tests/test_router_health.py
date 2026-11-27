"""Customer router monitoring: online/offline, escalation, unstable, weak signal, sector drops, AP signal reports."""
from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.billing.services import purchase_period
from apps.network.health import check_customer_links
from apps.network.models import CustomerLink, LiveSession, Site
from apps.operations.models import Device, InstallationJob
from apps.staff.models import Alert

from .helpers import make_customer, make_plan


class RouterHealthTests(TestCase):
    def setUp(self):
        self.plan = make_plan()
        self.site = Site.objects.create(name="Tower A", kind="tower", latitude=-1.4, longitude=36.9, last_seen=timezone.now(),
                                        heartbeat_token="tok-a")
        User.objects.create_user(username="kev", password="x" * 12, role="technician")
        self.custs = []
        for i in range(4):
            c = make_customer(f"07120000{i:02d}", f"Customer {i}", wallet=1500)
            c.site = self.site
            c.save()
            purchase_period(c, self.plan)
            self.custs.append(c)

    def online(self, c, now, started=None):
        LiveSession.objects.update_or_create(username=c.subscription.pppoe_username, defaults=dict(
            customer=c, site=self.site, kind="pppoe", started_at=started or now - timedelta(hours=1), updated_at=now, plan_down_mbps=10))

    def test_offline_escalates_then_recovers(self):
        now = timezone.now()
        c = self.custs[0]
        self.online(c, now)
        check_customer_links(now)
        self.assertEqual(CustomerLink.objects.get(customer=c).status, "online")
        LiveSession.objects.filter(customer=c).delete()
        with patch("apps.notifications.backends.ConsoleBackend.send") as sms:
            check_customer_links(now + timedelta(minutes=3))
            self.assertFalse(sms.called)  # too soon
            check_customer_links(now + timedelta(minutes=40))
            self.assertTrue(any("can't see your router" in call[0][1] for call in sms.call_args_list))
        self.assertTrue(Alert.objects.filter(dedupe_key=f"cust_offline:{c.pk}", status="open").exists())
        check_customer_links(now + timedelta(hours=3))
        job = InstallationJob.objects.get(customer=c, kind="repair")
        self.assertEqual(job.technician.username, "kev")
        check_customer_links(now + timedelta(hours=4))
        self.assertEqual(InstallationJob.objects.filter(customer=c, kind="repair").count(), 1)  # no duplicates
        self.online(c, now + timedelta(hours=5))
        check_customer_links(now + timedelta(hours=5))
        self.assertEqual(CustomerLink.objects.get(customer=c).status, "online")
        self.assertFalse(Alert.objects.filter(dedupe_key=f"cust_offline:{c.pk}").exclude(status="resolved").exists())

    def test_tower_down_and_sector_drop(self):
        now = timezone.now()
        for c in self.custs:
            self.online(c, now)
        check_customer_links(now)
        LiveSession.objects.all().delete()
        check_customer_links(now + timedelta(minutes=3))
        self.assertTrue(Alert.objects.filter(kind="sector_drop").exists())
        self.site.is_online = False
        self.site.save()
        CustomerLink.objects.update(status="online", status_since=now)
        check_customer_links(now + timedelta(minutes=6))
        self.assertEqual(set(CustomerLink.objects.values_list("status", flat=True)), {"tower_down"})

    def test_unstable_and_weak_signal_from_ap(self):
        now = timezone.now()
        c, d = self.custs[0], self.custs[1]
        for i in range(5):
            self.online(c, now + timedelta(minutes=i * 10), started=now + timedelta(minutes=i * 10))
            check_customer_links(now + timedelta(minutes=i * 10))
        self.assertEqual(CustomerLink.objects.get(customer=c).status, "unstable")
        Device.objects.create(serial="SXT1", kind="cpe", mac_address="AA:BB:CC:00:11:22", customer=d)
        r = APIClient().post("/api/network/cpe-signal/", {"clients": [{"mac": "aa-bb-cc-00-11-22", "signal": "-81@HT20-1", "ccq": "55"}]},
                             format="json", HTTP_X_SITE_TOKEN="tok-a")
        self.assertEqual(r.json()["updated"], 1)
        self.assertEqual(APIClient().post("/api/network/cpe-signal/", {"clients": []}, format="json", HTTP_X_SITE_TOKEN="bad").status_code, 403)
        self.online(d, now + timedelta(minutes=41))
        check_customer_links(now + timedelta(minutes=41))
        link = CustomerLink.objects.get(customer=d)
        self.assertEqual((link.status, link.signal_dbm, link.ccq_percent), ("weak", -81, 55))

    def test_admin_page(self):
        now = timezone.now()
        self.online(self.custs[0], now)
        check_customer_links(now)
        admin = User.objects.create_user(username="boss", password="x" * 12, role="admin")
        api = APIClient()
        api.force_authenticate(admin)
        d = api.get("/api/staff/routers/").json()
        self.assertEqual(d["summary"]["online"], 1)
        self.assertEqual(len(d["links"]), 4)
        self.assertEqual(d["links"][-1]["status"], "online")
        self.assertEqual(len(api.get("/api/staff/routers/?status=online").json()["links"]), 1)
