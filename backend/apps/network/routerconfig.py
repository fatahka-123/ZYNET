"""
Ready-to-import MikroTik configuration for each router, with every value filled in.

  core   the CCR2004: everything in network/mikrotik/zynet-ccr2004.rsc, plus the heartbeat script and the
         Zynet Wi-Fi login pages, in ONE file
  tower  a router on a trunk port (zynet-downstream-router.rsc) plus its heartbeat
  ap     a tower access point / sector: reports customer antenna signal (zynet-cpe-signal.rsc)

Templates live in router_templates/ (kept identical to network/mikrotik/, which a test checks).
Values come from the site (token, generated keys) and server settings (RADIUS secret, WireGuard server, public URL).
"""
import base64
import os
import re
import secrets
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from django.conf import settings

T = Path(__file__).parent / "router_templates"
ROLES = {"core": "Main router (CCR2004)", "tower": "Tower router (on a trunk port)", "ap": "Tower antenna / sector AP"}


def public_url():
    url = os.environ.get("PUBLIC_URL") or os.environ.get("RENDER_EXTERNAL_URL") or f"https://{os.environ.get('ZYNET_DOMAIN', 'zynet.co.ke')}"
    return url.rstrip("/")


def _host():
    return urlparse(public_url()).hostname or "zynet.co.ke"


def _wg_keypair():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey

    k = X25519PrivateKey.generate()
    priv = k.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
    pub = k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return base64.b64encode(priv).decode(), base64.b64encode(pub).decode()


def ensure_secrets(site):
    s = dict(site.router_secrets or {})
    changed = False
    if site.kind == "core" and not s.get("wg_private"):
        s["wg_private"], s["wg_public"] = _wg_keypair()
        changed = True
    for key, n in (("snmp", 12), ("backup", 18)):
        if not s.get(key):
            s[key] = secrets.token_urlsafe(n).replace("-", "x").replace("_", "y")
            changed = True
    if changed:
        site.router_secrets = s
        site.save(update_fields=["router_secrets"])
    return s


def readiness(site, role):
    """What's filled in automatically and what the owner must still set on the server."""
    radius = settings.RADIUS_NAS.get("secret", "")
    items = [
        {"label": "Site token for heartbeat and signal reports", "ok": bool(site.heartbeat_token), "help": ""},
        {"label": f"Zynet server address ({public_url()})", "ok": True,
         "help": "Set PUBLIC_URL on the server if routers should report to a different address."},
    ]
    if role == "core":
        items += [
            {"label": "RADIUS secret (shared by the router and the Zynet server)", "ok": bool(radius),
             "help": "Set RADIUS_NAS_SECRET on the server, then download again."},
            {"label": "WireGuard: Zynet server public key", "ok": bool(os.environ.get("WG_SERVER_PUBLIC_KEY")),
             "help": "Set WG_SERVER_PUBLIC_KEY on the server (from `wg show` on the server)."},
            {"label": "WireGuard: Zynet server public IP or name", "ok": bool(os.environ.get("WG_SERVER_ENDPOINT")),
             "help": "Set WG_SERVER_ENDPOINT (e.g. 203.0.113.10)."},
            {"label": "This router's WireGuard keys, SNMP community and backup password", "ok": True, "help": "Generated for this site."},
        ]
    return items


def _rsc_string(text):
    """Quote text for a RouterOS string: escape backslashes, quotes and $ (variables)."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$").replace("\n", "\\n") + '"'


def heartbeat_block(site, uplink):
    body = (T / "zynet-heartbeat.rsc").read_text()
    body = body.replace("CHANGE_ME_SITE_HEARTBEAT_TOKEN", site.heartbeat_token)
    body = body.replace('"ether1"', f'"{uplink}"', 1)
    body = body.replace("https://api.zynet.co.ke/api/network/heartbeat/", f"{public_url()}/api/network/heartbeat/")
    code = "\n".join(l for l in body.splitlines() if not l.startswith("#"))
    return ("# ---------- Heartbeat to Zynet (every minute) ----------\n"
            ":do { /system script remove [find name=zynet-heartbeat] } on-error={}\n"
            ":do { /system scheduler remove [find name=zynet-heartbeat] } on-error={}\n"
            "/system script add name=zynet-heartbeat policy=read,write,test source={\n" + code.strip() + "\n}\n"
            '/system scheduler add name=zynet-heartbeat interval=1m on-event="/system script run zynet-heartbeat" start-time=startup\n')


def build(site, role, uplink="ether1"):
    """Returns (filename, text). Secrets are included, so the file must be kept private."""
    if role not in ROLES:
        raise ValueError("Unknown router role")
    uplink = re.sub(r"[^A-Za-z0-9_.-]", "", uplink or "ether1") or "ether1"
    host = _host()
    s = ensure_secrets(site)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    head = (f"# Zynet {ROLES[role]} for site \"{site.name}\", generated {stamp}.\n"
            "# CONTAINS SECRETS: keep this file private and delete it from the router after importing.\n"
            "# On a reset router (no-defaults): drag this file into Winbox > Files, then in New Terminal:\n"
            f"#   /import file-name={role}-{_slug(site.name)}.rsc\n\n")
    if role == "core":
        t = (T / "zynet-ccr2004.rsc").read_text()
        rep = {
            "CHANGE_ME_RADIUS_SECRET": settings.RADIUS_NAS.get("secret") or "CHANGE_ME_RADIUS_SECRET",
            "CHANGE_ME_ROUTER_WG_PRIVATE_KEY": s.get("wg_private", "CHANGE_ME_ROUTER_WG_PRIVATE_KEY"),
            "CHANGE_ME_SERVER_WG_PUBLIC_KEY": os.environ.get("WG_SERVER_PUBLIC_KEY") or "CHANGE_ME_SERVER_WG_PUBLIC_KEY",
            "CHANGE_ME_SERVER_PUBLIC_IP": os.environ.get("WG_SERVER_ENDPOINT") or "CHANGE_ME_SERVER_PUBLIC_IP",
            "CHANGE_ME_SNMP": s["snmp"], "CHANGE_ME_BACKUP": s["backup"],
        }
        for k, v in rep.items():
            t = t.replace(k, v)
        # Write values straight into each command: some RouterOS versions lose top-level :local variables
        # between lines of an /import, which would leave the secret or keys empty.
        for var, key in (("$radiusSecret", "CHANGE_ME_RADIUS_SECRET"), ("$wgPrivateKey", "CHANGE_ME_ROUTER_WG_PRIVATE_KEY"),
                         ("$wgServerPublicKey", "CHANGE_ME_SERVER_WG_PUBLIC_KEY"), ("$wgServerEndpoint", "CHANGE_ME_SERVER_PUBLIC_IP")):
            t = re.sub(re.escape(var) + r"(?![A-Za-z0-9])", lambda m, v=rep[key]: f'"{v}"', t)
        t = t.replace("#  BEFORE IMPORTING: replace every CHANGE_ME value. Import on a fresh router with:",
                      "#  All values are filled in for this site. Import on a fresh router with:")
        if host != "zynet.co.ke":  # let unpaid hotspot users reach wherever the Wi-Fi page is actually hosted
            t = t.replace("add dst-host=fonts.gstatic.com", f"add dst-host={host}\nadd dst-host=fonts.gstatic.com")
        old = re.search(r"# Upload zynet-heartbeat\.rsc.*?start-time=startup\n", t, re.S)
        if old:
            t = t.replace(old.group(0), heartbeat_block(site, uplink))
        t = t.replace(':log info "Zynet core configuration applied"', hotspot_files() + ':log info "Zynet core configuration applied"')
        body = t
    elif role == "tower":
        t = (T / "zynet-downstream-router.rsc").read_text().replace("CHANGE_ME_TOWER_NAME", _slug(site.name))
        t = t.replace('("zynet-" . $siteName)', f'"zynet-{_slug(site.name)}"').replace('("Zynet downstream router ready: " . $siteName)', f'"Zynet downstream router ready: {_slug(site.name)}"')
        start = t.index("# Heartbeat: add this router as a Site")
        end = t.index("/interface bridge set br-zynet frame-types")
        body = t[:start] + heartbeat_block(site, "vlan99-infra") + "\n" + t[end:]
    else:
        t = (T / "zynet-cpe-signal.rsc").read_text()
        t = t.replace("CHANGE_ME_SITE_HEARTBEAT_TOKEN", site.heartbeat_token)
        body = t.replace("https://zynet.co.ke/api/network/cpe-signal/", f"{public_url()}/api/network/cpe-signal/")
        body = (":do { /system script remove [find name=zynet-cpe-signal] } on-error={}\n"
                ":do { /system scheduler remove [find name=zynet-cpe-signal] } on-error={}\n") + body
    leftover = sorted(set(re.findall(r"CHANGE_ME_[A-Z_]+", body)))
    if leftover:
        head += "# STILL TO FILL IN before importing (set them on the server and download again): " + ", ".join(leftover) + "\n\n"
    return f"{role}-{_slug(site.name)}.rsc", head + body


def hotspot_files():
    """Write the Zynet Wi-Fi login pages straight onto the router, pointing at this server."""
    out = ["# ---------- Zynet Wi-Fi login pages (open the payment page on the Zynet server) ----------"]
    for name in ("login.html", "status.html", "alogin.html"):
        html = (T / "hotspot" / name).read_text().replace("https://zynet.co.ke", public_url())
        out.append(f":do {{ /file remove [find name=\"hotspot/{name}\"] }} on-error={{}}")
        out.append(f"/file add name=\"hotspot/{name}\" contents={_rsc_string(html)}")
    return "\n".join(out) + "\n\n"


def _slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:30] or "site"


def server_peer(site):
    """What to add on the Zynet server's WireGuard so the core router can connect."""
    s = ensure_secrets(site)
    if not s.get("wg_public"):
        return ""
    return f"[Peer]\n# {site.name}\nPublicKey = {s['wg_public']}\nAllowedIPs = 10.255.0.1/32\n"
