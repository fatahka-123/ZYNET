<p align="center"><img src="frontend/public/brand/zynet-mark.svg" width="72" alt="Zynet"></p>

# Zynet: Beyond Connection

A complete platform for Zynet, a home internet and Wi-Fi hotspot provider in Kenya: the website, the customer app,
the hotspot portal, admin, technician and agent apps, the billing and automation backend, and the
MikroTik CCR2004 + FreeRADIUS network configuration.

> A customer pays by M-Pesa, bank or card. Zynet recognises who paid and switches their internet on
> in seconds. Reminders, upgrades, outages, hotspots and support follow the same rule: automatic by
> default, people only for exceptions.

## What's inside

| Folder | What it is |
|---|---|
| `backend/` | Django REST API: payments, billing, network control, AI assistant, USSD/WhatsApp, staff APIs. 59 automated tests. |
| `frontend/` | Next.js app: public website, customer PWA, hotspot captive portal, admin, technician and agent apps. |
| `network/` | RouterOS v7 config for the **CCR2004-1G-12S+2XS**, heartbeat script, hotspot login page, FreeRADIUS. |
| `docs/FEATURES.md` | Every feature we planned, where it lives, and what still needs your accounts or hardware. |

## Try it on your computer (Windows, Mac or Linux)

You need Python 3.12+ and Node.js 22+.

**1. Backend** (first terminal)
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate            # Windows  (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
set DJANGO_DEBUG=true             # Windows  (Mac/Linux: export DJANGO_DEBUG=true)
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

**2. Website and apps** (second terminal)
```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. Demo password for every account: `Zynet-Demo-2026`

| Sign in as | Login | Opens |
|---|---|---|
| Customer | `0712000001` | Customer app |
| Owner / admin | `owner` | Admin dashboard |
| Support | `support` | Admin dashboard (support view) |
| Technician | `tech` | Technician app |
| Agent | `agent` | Agent app |

The Zynet Wi-Fi portal is at http://localhost:3000/hotspot (data packages from KSh 10). Payments need Daraja sandbox keys in
`backend/.env` (see `.env.example`). Until then, SMS and router actions are printed in the backend terminal.

## Logo and brand

The Zynet logo (crossing orbits, satellites and glowing core) is built into every app from the brand artwork,
with a light-background version, app icons (`frontend/public/icons/`) and logo files (`frontend/public/brand/`).
The app colours are taken from the logo. To use a raster file instead, set `NEXT_PUBLIC_BRAND_LOGO=/brand/file.png`.

## Going live

1. Get the approvals first: written Starlink resale permission, CA licence, ODPC registration.
2. A cloud server (Ubuntu) with Docker. Copy `backend/.env.example` to `.env`, fill in every secret.
3. `docker compose up -d --build` starts Postgres, Redis, API, workers, website and FreeRADIUS.
4. HTTPS in front (Nginx + Let's Encrypt, or Cloudflare): `zynet.co.ke` → port 3000, `api.zynet.co.ke` → 8000.
5. Register Daraja C2B URLs, set up WireGuard to the router, configure the CCR2004 (`network/README.md`).
6. Pilot with 10 to 20 customers, then a penetration test before scaling.

## Security

Defence in depth: strong password hashing, SMS codes, role-based access, rate limits, signed webhooks,
duplicate-proof payments, hardened uploads, strict browser security headers, an append-only audit log,
and a locked-down router. Every push runs tests, a Django production check and a security scan (`.github/workflows/ci.yml`).

**Never commit `.env` files or real keys.** This repository is public; consider making it private in GitHub settings.


## Going live

Step-by-step server setup with automatic HTTPS: [docs/DEPLOY.md](docs/DEPLOY.md).
