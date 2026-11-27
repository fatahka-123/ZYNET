# Zynet network: CCR2004-1G-12S+2XS + FreeRADIUS

> **Easiest way:** Admin > **Router setup**. Pick a site and a router (main CCR2004, tower router or tower
> antenna) and download its file with every value already filled in (site token, WireGuard keys, RADIUS secret,
> SNMP and backup passwords, server address, Wi-Fi login pages). Drag it into Winbox > Files and `/import` it.
> Customer home routers are set up by the technician from the job in the technician app, which shows the
> customer's PPPoE username and password with steps for MikroTik, TP-Link, Tenda, Huawei/ZTE and others.
> The files below are the templates that page uses (kept in sync with `backend/apps/network/router_templates/`).

```
Starlink ──ether1──► CCR2004 ──sfp-sfpplus1 (VLAN trunk)──► switch ──► sector APs ──► customer CPE ──► home router
   (2nd Starlink) ──sfp-sfpplus2 (S+RJ10)──┘        │
                                                    └── WireGuard ──► Zynet cloud: backend + FreeRADIUS + PostgreSQL
```

## What you need besides the router
- **SFP+ modules:** the CCR2004 has only ONE copper port (ether1, used for Starlink). For a copper switch,
  buy a MikroTik **S+RJ10** (10G copper) or **S-RJ01** (1G copper) module; for fibre, an SFP+ LR/SR pair.
- A managed switch with VLAN support (e.g. MikroTik CRS3xx) and sector APs + customer CPEs (e.g. MikroTik
  mANTBox / SXTsq or Ubiquiti), set to the VLANs below.
- A UPS: the CCR2004 draws about 18 W; Starlink 50 to 75 W.

## Steps (milestone 2 lab)
1. Start the cloud side: `docker compose up -d` from the repo root (Postgres, Redis, backend, FreeRADIUS).
   Load `freeradius/schema.sql` into the `radius` database.
2. Create a WireGuard peer on the cloud server (10.255.0.2) and note its public key.
3. In the admin dashboard, add a Site ("Core"), then copy its heartbeat token.
4. Edit `mikrotik/zynet-ccr2004.rsc`: replace every `CHANGE_ME`.
5. Pick your port roles at the top of the Interfaces section (the defaults suit most starts). Set the token in `mikrotik/zynet-heartbeat.rsc` and upload it to Files. Reset the router (`no-defaults=yes`),
   upload and `/import` the main file. Upload `hotspot/login.html`, `status.html` and `alogin.html` to the
   router's `hotspot` folder.
6. In the backend `.env`: `RADIUS_BACKEND=apps.network.radius.FreeRadiusSQLBackend`, `RADIUS_DB_*`,
   `RADIUS_NAS_HOST=10.255.0.1`, `RADIUS_NAS_SECRET=` the same secret.
7. Test: register a customer, pay in the Daraja sandbox, put the PPPoE username/password from the app on a
   test router on VLAN 20. It should connect at the plan's speed; an upgrade changes speed live (CoA).

## Connecting several routers to the CCR2004

```
                         ┌── sfp-sfpplus1 (TRUNK) ── Tower A router ── sector APs ── homes
Starlink ── ether1 ──► CCR2004 ── sfp-sfpplus3 (TRUNK) ── Tower B router ── ...
                         ├── sfp-sfpplus6..9 (PPPoE) ── any plain router / AP / unmanaged switch ── homes
                         ├── sfp-sfpplus10 (HOTSPOT) ── hotspot AP
                         └── sfp-sfpplus11 (MGMT) ── your laptop
```

- **TRUNK ports (sfp-sfpplus1, 3, 4, 5):** for MikroTik routers or managed switches. On each one, run
  `mikrotik/zynet-downstream-router.rsc`. It carries home customers (VLAN 20), hotspot users (VLAN 30)
  and management (VLAN 99) back to the core; it gets its own management IP automatically (10.99.0.x).
- **PPPoE ports (6 to 9):** plug in any router, AP or unmanaged switch with no setup; customers behind it dial PPPoE.
- **One brain:** every login, speed, data limit, payment and outage credit is handled by the core + RADIUS, so
  adding a router never needs billing changes. Add each router as a Site in the admin dashboard and give it
  the heartbeat script: then you see each tower online/offline, and an outage at one tower only notifies the
  customers behind it.
- **How many?** The core bridges VLANs in hardware; PPPoE and hotspot logins are handled by the CCR2004's
  CPU, which comfortably serves the first several hundred subscribers. Beyond that, the next step is a
  second core or a dedicated PPPoE concentrator; the platform already supports several routers asking RADIUS.
- **Wireless sector APs:** set them to bridge mode (AP-bridge / station-bridge) so the customer CPE's PPPoE
  passes straight through to the core.

## VLAN plan
| VLAN | Use | Network |
|---|---|---|
| 10 | Management | 10.10.0.0/24 |
| 20 | Home subscribers (PPPoE) | 100.64.0.0/16 pool |
| 30 | Public hotspot | 10.30.0.0/22 |
| 99 | Infrastructure / backhaul | 10.99.0.0/24 |

## Capacity notes
- Speeds are enforced per customer by RADIUS (`Mikrotik-Rate-Limit`). FastTrack is limited to management
  traffic so customer limits always apply.
- One Starlink is shared by everyone: sell plans on measured busy-hour capacity, and watch the capacity page in
  the admin dashboard. A second Starlink on sfp-sfpplus2 gives failover now and load sharing later.

## Customer router monitoring

The admin's **Customer routers** page (`/admin/routers`) shows every paying customer's connection: working, keeps
reconnecting, weak signal, offline, or tower offline. It works out of the box from RADIUS accounting (the customer's
router signs in by PPPoE), so it works with any customer router.

For signal strength, load `mikrotik/zynet-cpe-signal.rsc` on each MikroTik tower access point (sector) with that
tower's site token. Outdoor units are matched to customers by MAC address: scan the unit at installation (the
technician app records it) or it is learned from the customer's first PPPoE session.

What happens automatically (times are set in Admin → Settings):
- offline 30 minutes while paid up: the customer gets an SMS with simple checks and staff get an alert
- offline 2 hours: a repair job is opened and given to the least busy technician; the customer is told
- 3 or more customers on one working tower drop together: one critical "sector" alert (check that AP)
- 4+ reconnections in an hour: "keeps dropping" alert (power, cable or router fault)
- signal at or below -75 dBm: "weak signal" alert (re-align the antenna)
- back online: alerts resolve themselves
