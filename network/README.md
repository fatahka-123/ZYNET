# Zynet network: CCR2004-1G-12S+2XS + FreeRADIUS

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
5. Set the token in `mikrotik/zynet-heartbeat.rsc` and upload it to Files. Reset the router (`no-defaults=yes`),
   upload and `/import` the main file. Upload `hotspot/login.html`, `status.html` and `alogin.html` to the
   router's `hotspot` folder.
6. In the backend `.env`: `RADIUS_BACKEND=apps.network.radius.FreeRadiusSQLBackend`, `RADIUS_DB_*`,
   `RADIUS_NAS_HOST=10.255.0.1`, `RADIUS_NAS_SECRET=` the same secret.
7. Test: register a customer, pay in the Daraja sandbox, put the PPPoE username/password from the app on a
   test router on VLAN 20. It should connect at the plan's speed; an upgrade changes speed live (CoA).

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
