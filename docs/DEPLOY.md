# Putting Zynet online

This puts the website, customer app, agent app, technician app, admin dashboard, Wi-Fi page, payments, RADIUS and all
background automation on **one server** with automatic HTTPS. Plan on about an hour the first time.

## 1. What you need

- **A server**: a VPS with 2 vCPU, 4 GB RAM, 60 GB SSD, Ubuntu 24.04. A Nairobi data centre keeps M-Pesa callbacks and the
  Wi-Fi page fast; any provider with a fixed public IP works.
- **The domain** `zynet.co.ke` (or yours). In its DNS, create **A records** pointing at the server's IP for:
  `@`, `www`, `app`, `admin`, `agent`, `tech`, `wifi`.
- **Accounts and keys** (put them in `.env` in step 3):
  - Safaricom Daraja: consumer key/secret, shortcode, passkey (production approval for STK Push and C2B).
  - An SMS provider (Africa's Talking or similar): API key and sender ID.
  - Email (SMTP) for password resets by email and alert emails.
  - Optional: bank webhook secret / verification URL, Paystack keys for cards, WhatsApp Business token,
    Anthropic API key for the Zyra assistant (without it Zyra uses built-in answers).

## 2. Prepare the server

```sh
ssh root@YOUR_SERVER_IP
apt update && apt -y upgrade
curl -fsSL https://get.docker.com | sh
ufw allow 22,80,443/tcp && ufw allow 51820/udp && ufw enable     # 51820 = WireGuard from the MikroTik
git clone https://github.com/fatahka-123/ZYNET.git /opt/zynet && cd /opt/zynet
```

## 3. Fill in the settings

```sh
cp .env.example .env
nano .env
```

Fill in every `change-me` value with long random text (`openssl rand -base64 36` makes one), then copy the payment, SMS
and email keys from `backend/.env.example` into `.env` and fill them in. Use the **same** password for `DATABASE_PASSWORD`
and `RADIUS_DB_PASSWORD`.

## 4. Start everything

```sh
docker compose up -d --build
docker compose exec api python manage.py createsuperuser      # your owner account for /admin
docker compose ps                                             # everything should say "running"
```

Open `https://zynet.co.ke`. The HTTPS certificate appears within a minute of first visit.

| Address | Who it's for |
|---|---|
| `zynet.co.ke` | Public website |
| `app.zynet.co.ke` → `/app` | Customer app (install it from the browser menu: "Add to home screen") |
| `admin.zynet.co.ke` → `/admin` | Admin dashboard |
| `agent.zynet.co.ke` → `/agent` | Agent app |
| `tech.zynet.co.ke` → `/tech` | Technician app |
| `wifi.zynet.co.ke` | Zynet Wi-Fi page (hotspot) |

## 5. Connect M-Pesa

In the Daraja portal, register these URLs (replace the token with `MPESA_CALLBACK_TOKEN` from `.env`):

- STK callback: `https://zynet.co.ke/api/payments/mpesa/stk/callback/<token>/`
- C2B validation: `https://zynet.co.ke/api/payments/mpesa/c2b/validation/<token>/`
- C2B confirmation: `https://zynet.co.ke/api/payments/mpesa/c2b/confirmation/<token>/`

Make a KSh 10 test from the Wi-Fi page: the code should arrive by SMS within seconds.

## 6. Connect the MikroTik CCR2004

Follow `network/README.md`. In short: load `network/mikrotik/zynet-ccr2004.rsc`, set up the WireGuard tunnel to this
server (RADIUS listens only on the tunnel address `10.255.0.2`), add the heartbeat script, and put `wifi.zynet.co.ke`
and `zynet.co.ke` in the hotspot walled garden so people can pay before they're online. Once the router talks to
RADIUS, **Live network** in the admin shows real users and speeds within a minute.

## 7. First day checklist

- Admin → Settings: business name, support phone, Paybill, alert phone numbers and emails.
- Admin → Plans: check prices; add hotspot packages from KSh 10.
- Admin → Sites: add each tower and hotspot with its location (used for coverage checks and alerts).
- Admin → Team: add technicians and support staff. Admin → Agents: add shops and load their float.
- Print QR posters (Admin → QR posters) for each hotspot.

## Keeping it running

- **Backups**: `crontab -e` and add `0 2 * * * /opt/zynet/deploy/backup.sh` (keeps 14 days in `/opt/zynet/backups`).
  Copy that folder off the server weekly.
- **Updates**: `cd /opt/zynet && git pull && docker compose up -d --build`. Database changes apply automatically.
- **Logs**: `docker compose logs -f api` (or `worker`, `beat`, `freeradius`, `caddy`).
- **Phone apps**: the customer, agent and technician apps install from the browser as apps (PWA). For Google Play,
  wrap the same addresses with a Trusted Web Activity (Bubblewrap) once the site is live; no separate code is needed.

## Quick preview on Render

The repo includes a Render Blueprint (`render.yaml`) that runs everything in one container with free Redis.

1. In Render: **New → Blueprint**, connect GitHub, pick **fatahka-123/ZYNET**, and click **Apply**.
2. Wait for the first build (about 10 minutes). Open the `zynet` service's `onrender.com` address.
3. `DEMO_DATA=1` fills it with demo customers, sites and sales. Every demo login uses the password `Zynet-Demo-2026`:
   staff `owner` (admin), `tech` (technician), `support`; agent `agent`; customer phone `0712000001`.
   Staff and agents sign in at `/login?staff=1`.

Before real customers use it: set `DEMO_DATA` to `0`, delete or change the demo logins, and add your M-Pesa, SMS and email keys
in the service's Environment tab. Free Render services sleep after 15 minutes idle (the first visit takes about a minute to wake),
and the preview keeps data in a file inside the app that resets to demo data on restart. For real use, add a Postgres
database (set the DATABASE_* variables) or use the server setup above.

## Cloudflare (everything on Cloudflare Containers)

`cloudflare/` runs the whole platform (website, customer, agent, technician and admin apps, the API and background
jobs) on Cloudflare: a Worker in front of one Cloudflare Container built from `Dockerfile.render`.

- Needs the **Workers Paid plan** (USD 5/month) because Containers are not on the free plan.
- Data lives in SQLite inside the container, like the Render preview: it resets to demo data when the container
  restarts. For real customers add a Postgres database and set the `DATABASE_*` values as Worker secrets.
- The container sleeps after 20 idle minutes; the next visit wakes it in about 30 to 60 seconds.

Connect it once in the Cloudflare dashboard: **Workers & Pages → Create → Import a repository → fatahka-123/ZYNET**, then:

| Setting | Value |
|---|---|
| Project name | `zynet` |
| Root directory | `/` |
| Build command | `cd cloudflare && npm ci` |
| Deploy command | `cd cloudflare && npx wrangler deploy` |

Every push to `main` redeploys. Payment, SMS and email keys go in the Worker's **Settings → Variables and Secrets**
using the same names as `backend/.env.example` (the list the Worker forwards is in `cloudflare/src/index.ts`).
