"""Ready-to-import router configs and the technician's customer router login."""
import os
import re
from pathlib import Path
from unittest.mock import patch

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.network.models import Site
from apps.network.routerconfig import build, server_peer
from apps.operations.models import InstallationJob

from .helpers import make_customer, make_plan

ENV = {"PUBLIC_URL": "https://zynet.example.net", "WG_SERVER_PUBLIC_KEY": "c2VydmVyLXB1Yi1rZXktZm9yLXRlc3RzLTEyMzQ1Njc4OTA=",
       "WG_SERVER_ENDPOINT": "203.0.113.10"}


def balanced(text):
    depth = 0
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            continue
        clean = re.sub(r'"(?:\\.|[^"\\])*"', '""', line)  # ignore braces inside strings
        depth += clean.count("{") - clean.count("}")
        assert depth >= 0, line
    return depth == 0


@override_settings(RADIUS_NAS={"host": "10.255.0.1", "coa_port": 3799, "secret": "radius-shared-secret"})
class RouterConfigTests(TestCase):
    def setUp(self):
        self.core = Site.objects.create(name="Zynet Core", kind="core", latitude=-1.4, longitude=36.9)
        self.tower = Site.objects.create(name="Kitengela East Tower", kind="tower", latitude=-1.4, longitude=36.9)

    @patch.dict(os.environ, ENV)
    def test_core_file_complete(self):
        name, text = build(self.core, "core")
        self.assertEqual(name, "core-zynet-core.rsc")
        self.assertNotIn("CHANGE_ME", text)
        self.core.refresh_from_db()
        s = self.core.router_secrets
        for v in (self.core.heartbeat_token, s["wg_private"], s["snmp"], s["backup"], "radius-shared-secret", ENV["WG_SERVER_ENDPOINT"]):
            self.assertIn(v, text)
        self.assertIn("https://zynet.example.net/api/network/heartbeat/", text)
        self.assertIn("add dst-host=zynet.example.net", text)          # walled garden reaches the Wi-Fi page host
        self.assertNotIn("/file get zynet-heartbeat.rsc", text)          # heartbeat inline: one file only
        self.assertIn('/file add name="hotspot/login.html"', text)
        self.assertIn("\\$(mac-esc)", text)                              # RouterOS variables escaped in page contents
        self.assertTrue(balanced(text))
        for var in ("$radiusSecret", "$wgPrivateKey", "$wgServerPublicKey", "$wgServerEndpoint"):
            self.assertNotIn(var, text)                                   # values written into the commands
        self.assertIn('secret="radius-shared-secret"', text)
        build(self.core, "core")
        self.core.refresh_from_db()
        self.assertEqual(self.core.router_secrets["wg_private"], s["wg_private"])  # same keys every download
        self.assertIn(s["wg_public"], server_peer(self.core))

    def test_missing_server_values_are_flagged(self):
        with patch.dict(os.environ, {"WG_SERVER_PUBLIC_KEY": "", "WG_SERVER_ENDPOINT": ""}):
            _, text = build(self.core, "core")
        self.assertIn("STILL TO FILL IN", text)
        self.assertIn("CHANGE_ME_SERVER_WG_PUBLIC_KEY", text)

    @patch.dict(os.environ, ENV)
    def test_tower_and_ap(self):
        _, tower = build(self.tower, "tower")
        self.assertNotIn("CHANGE_ME", tower)
        self.assertIn('/system identity set name="zynet-kitengela-east-tower"', tower)
        self.assertNotIn("$siteName", tower.split(":local siteName")[1])
        self.assertIn(self.tower.heartbeat_token, tower)
        self.assertIn('"vlan99-infra"', tower)
        self.assertLess(tower.index("zynet-heartbeat"), tower.index("vlan-filtering=yes\n"))
        self.assertTrue(balanced(tower))
        _, ap = build(self.tower, "ap")
        self.assertNotIn("CHANGE_ME", ap)
        self.assertIn("https://zynet.example.net/api/network/cpe-signal/", ap)
        self.assertTrue(balanced(ap))

    def test_templates_match_network_folder(self):
        repo = Path(__file__).resolve().parents[2] / "network" / "mikrotik"
        if not repo.exists():
            self.skipTest("network folder not present")
        here = Path(__file__).resolve().parents[1] / "apps" / "network" / "router_templates"
        for f in repo.glob("*.rsc"):
            self.assertEqual(f.read_text(), (here / f.name).read_text(), f"{f.name} differs from the app copy")
        for f in (repo / "hotspot").glob("*.html"):
            self.assertEqual(f.read_text(), (here / "hotspot" / f.name).read_text())

    @patch.dict(os.environ, ENV)
    def test_api_admin_only(self):
        admin = User.objects.create_user(username="boss", password="x" * 12, role="admin")
        support = User.objects.create_user(username="sup", password="x" * 12, role="support")
        api = APIClient()
        api.force_authenticate(support)
        self.assertEqual(api.get("/api/staff/router-setup/").status_code, 403)
        self.assertEqual(api.get(f"/api/staff/router-setup/{self.core.pk}/?role=core").status_code, 403)
        api.force_authenticate(admin)
        d = api.get("/api/staff/router-setup/").json()
        self.assertEqual({s["default_role"] for s in d["sites"]}, {"core", "tower"})
        r = api.get(f"/api/staff/router-setup/{self.core.pk}/?role=core&uplink=ether1")
        self.assertEqual(r.status_code, 200)
        self.assertIn("attachment", r["Content-Disposition"])
        self.assertEqual(api.get(f"/api/staff/router-setup/{self.core.pk}/?role=bad").status_code, 400)


class TechnicianRouterLoginTests(TestCase):
    def test_assigned_technician_gets_pppoe_login(self):
        plan = make_plan()
        c = make_customer()
        t1 = User.objects.create_user(username="t1", password="x" * 12, role="technician")
        t2 = User.objects.create_user(username="t2", password="x" * 12, role="technician")
        job = InstallationJob.objects.create(customer=c, technician=t1, plan=plan, status="assigned")
        api = APIClient()
        api.force_authenticate(t1)
        login = api.get(f"/api/tech/jobs/{job.pk}/").json()["router_login"]
        self.assertEqual(login["username"], c.account_number.lower())
        self.assertGreaterEqual(len(login["password"]), 8)
        self.assertEqual(login["password"], c.subscription.pppoe_password)
        api.force_authenticate(t2)
        self.assertEqual(api.get(f"/api/tech/jobs/{job.pk}/").status_code, 404)
