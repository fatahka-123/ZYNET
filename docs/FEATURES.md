# Zynet feature checklist

Every idea from the original plan, the innovation list and later requests, and where it lives.
**Built** = working code with tests. **Needs setup** = code is done; needs accounts, keys or hardware you provide.
**Next** = designed and scaffolded, finished in a later milestone.

## Payments and billing
| Feature | Status | Where |
|---|---|---|
| M-Pesa STK Push with server-side confirmation | Built, needs Daraja keys | `backend/apps/payments` |
| M-Pesa Paybill (C2B) with account-number validation | Built, needs Daraja keys | `payments/views.py` |
| Bank payments auto-identified (bank app → Paybill, bank webhooks, CSV statements) | Built | `payments/matching.py` |
| Customer enters bank transaction ID + amount: verified instantly (payment already received, or bank API), else auto-matched when the bank's notice arrives | Built + tested; bank API needs `BANK_VERIFY_URL` | `claim_bank_payment`, `/app/pay` |
| Card / gateway payments (Paystack-style webhook) | Built, needs gateway account | `payments/views.py` |
| Agent cash payments | Built | `apps/agents` |
| Matching engine: request, account number, phone, learned family phones and bank names, unmatched queue | Built | `payments/matching.py` |
| Duplicate-proof payments (each provider transaction once) | Built | `Payment` unique constraint |
| Automatic activation on payment | Built | `billing/services.py` |
| Wallet, overpayment credit, prepay several months, auto-renew | Built | `customers`, `billing` |
| Reminders 2 days before and on billing day (SMS, WhatsApp, push, quiet hours, once per cycle) | Built | `notifications/services.py` |
| Prorated smart upgrades, live speed change (CoA) | Built | `billing/services.py` |
| Downgrades at renewal | Built | `billing/services.py` |
| Daily / weekly / monthly plans | Built | `plans` |
| Borrow-a-day credit, auto-repaid | Built | `billing/services.py` |
| Pay for someone / diaspora / split bill | Built | `/pay`, `api/pay-for/` |
| Pause subscription (14 days a year), approved by an admin only | Built | `billing/services.py`, `/admin/pauses` |
| Coupons: percent, fixed, free hours, limits, first-payment-only | Built | `apps/hotspot` |
| Referral rewards (both sides, once) | Built | `billing/services.py` |
| Equipment on instalments | Next | Device model ready; billing schedule in a later milestone |
| Receipts (printable / PDF) | Built | `/app/receipts` |
| STK reconciliation for missing callbacks | Built | `payments/tasks.py` |

## Hotspots
| Feature | Status | Where |
|---|---|---|
| Data packages from KSh 10 (data + speed + validity), "Zynet Wi-Fi" entry icon | Built | `/hotspot`, `seed_plans` |
| Pay, then the one-time code is sent only by SMS to the paying number; enter it to activate | Built + tested | `/hotspot`, `CodeEntry` |
| QR posters per hotspot and QR voucher cards (scan opens the Wi-Fi page, code filled in) | Built | `/admin/qr`, `/admin/catalogue` |
| One-time codes locked to the first device (MAC + Simultaneous-Use in RADIUS): can't be shared | Built + tested | `hotspot/services.py`, `network/radius.py` |
| Data limit enforced by the router (Mikrotik-Total-Limit) | Built, needs RADIUS | `network/radius.py` |
| "Almost finished" (80% used or 15 min left) and "finished" SMS, live data-left meter with Buy more | Built + tested | `apply_voucher_usage`, `HotspotSession` |
| Captive portal: pick package, pay by STK, auto-login | Built, needs router | `/hotspot`, `network/mikrotik/hotspot/*.html` |
| Voucher codes (hashed, single-use, throttled against guessing) | Built | `hotspot/models.py` |
| Paybill account `HOTSPOT` | Built | `payments/matching.py` |
| Agent-sold and printable batch vouchers | Built | `/agent`, `/admin/catalogue` |
| Free roaming for home subscribers | Built | `api/hotspot/roaming/` |

## Network (CCR2004-1G-12S+2XS)
| Feature | Status | Where |
|---|---|---|
| RouterOS v7 config: WAN, VLANs, PPPoE, hotspot, RADIUS, CoA, firewall, WireGuard, backups | Built, test on your router | `network/mikrotik/` |
| Several routers on one CCR2004: 4 trunk ports, 4 plug-and-play PPPoE ports, hotspot and management ports; downstream router template | Built, test on your routers | `zynet-ccr2004.rsc`, `zynet-downstream-router.rsc` |
| FreeRADIUS + PostgreSQL | Built, needs server | `network/freeradius/` |
| Speed per customer from RADIUS, live changes | Built | `network/radius.py` |
| Second Starlink failover | Built (config, disabled by default) | `.rsc` |
| Safe browsing (family DNS) for any router | Built | address list + DNS redirect |
| Off-peak speed boost 1am to 6am | Built | `billing/services.py` + Celery |
| Router heartbeat, automatic outage detection and recovery | Built | `network/services.py`, `zynet-heartbeat.rsc` |
| Outage credits added automatically | Built | `resolve_incident` |
| Public status page | Built | `/status` |
| Network Doctor (one-tap diagnosis, auto ticket) | Built | `/app/doctor` |
| Coverage checker | Built (distance-based) | `/coverage` · line-of-sight with elevation data: Next |
| Capacity planner | Built | `/admin/analytics` |
| Power-aware sites (battery/solar) | Built (via heartbeat and site checks) | `network/services.py` |
| Usage from RADIUS accounting | Built, needs RADIUS | `import_usage_from_radacct` |
| Managed home Wi-Fi (TR-069 / GenieACS) | Built, needs GenieACS + managed routers | `operations/acs.py`, `/app/family` |
| Local caching server, neighbour relay rewards, multi-satellite upstream | Next | network expansion phase |

## Apps and experience
| Feature | Status | Where |
|---|---|---|
| Public website (home, plans, coverage, join, status, hotspots, business, help, pay for someone) | Built | `frontend/app/(site)` |
| Customer app (PWA, installable, offline page, push) | Built | `frontend/app/customer` (`/customer`) |
| Admin dashboard (overview, customers, payments, support, network, jobs, catalogue, agents, analytics, audit) | Built | `frontend/app/admin` |
| Technician app (jobs, alignment meter, QR scanning, completion with photos, site checks) | Built | `frontend/app/technician` (`/technician`) |
| Agent app (sell vouchers, renew for cash, register customers, commissions) | Built | `frontend/app/agent` |
| Zynet logo (from the brand artwork) in every app, app icons, logo files | Built | `components/Logo.tsx`, `public/brand/`, `public/icons/` |
| 7 colour themes matched to the logo + auto dark mode, saved per user | Built | `globals.css`, `/app/settings` |
| English and Kiswahili | Built (key screens) | `lib/i18n.tsx` |
| Photo complaints (validated, metadata stripped, private) | Built | `support` |
| AI assistant "Zyra" (Claude with safe tools; offline rules engine fallback) | Built, add `ANTHROPIC_API_KEY` for full AI | `apps/assistant` |
| AI summary of complaint photos | Built, needs API key + Celery | `assistant/engine.py` |
| USSD menu | Built, needs Africa's Talking USSD code | `channels/views.py` |
| WhatsApp assistant | Built, needs WhatsApp Business API | `channels/views.py` |
| SMS OTP sign-in | Built | `customers/views.py` |
| Password reset and change with a code by SMS or email (customer's choice), confirmation on the same channel, other devices signed out | Built + tested | `accounts/reset.py`, `/forgot`, Settings |
| Settings everywhere: website (theme, language), customer app (details, email, password, theme, language, alerts, pause, privacy), staff/technician/agent (account, password, theme), admin business settings applied live | Built + tested | `/admin/settings`, `staff/models.py` |
| Privacy centre (consents, data download, deletion request) | Built | `/app/settings` |
| Churn prediction | Built (rule-based scores) | `/admin/analytics` |
| Multi-tenant field (for licensing to other ISPs) | Started (`tenant` on customers) | full tenant isolation: Next |
| Native Android / iOS apps, passkeys, digital twin, AI forecasting, community voting, green dashboard | Future | roadmap |

## Security
| Control | Status |
|---|---|
| Argon2 passwords, strong-password rules, SMS OTP with attempt limits | Built |
| Role-based access (owner, admin, support, finance, technician, agent, customer), customers see only their own data | Built + tested |
| Rate limits on login, payments, vouchers, AI chat | Built + tested |
| Signed webhooks (bank HMAC-SHA256, card HMAC-SHA512, WhatsApp), secret M-Pesa callback paths + IP allow-list | Built + tested |
| Raw callback log, append-only audit log | Built |
| Photo upload hardening | Built + tested |
| CSP, HSTS, secure cookies, no-framing, nosniff (API and website) | Built |
| Router: management only over VLAN/WireGuard, customer isolation, services locked down | Built (config) |
| CI: tests, Django deploy check, Bandit security scan, frontend build on every push | Built |
| External penetration test before launch | To do before taking real money |

No system can honestly be called "uncrackable". This is defence in depth: many independent layers, so one
mistake doesn't expose everything, plus logs to detect and recover fast.

## Admin control centre (latest release)

- **Live network** (`/admin/noc`): every site with a 6-hour traffic chart, load against capacity, internet-link latency and loss, power and battery. A "Who's online" table shows every home and hotspot user's live download and upload speed against their plan, IP, data used and session start. It refreshes every 15 seconds.
- **Alerts** (`/admin/alerts`), raised automatically for:
  - site offline (critical), low battery, a site 90% busy, a poor internet link
  - unmatched payments, M-Pesa paid without a callback
  - password guessing, Wi-Fi code sharing
  - Network Doctor faults, pause requests, coverage demand hotspots
  Each alert can be acknowledged ("I'm on it") or resolved. Critical alerts go to admins by SMS and email (configurable in Settings). Sidebar badges show counts.
- **People management:**
  - Register home customers from the admin (they get an SMS and set their own password).
  - Delete customer accounts. An account with payment history is closed and anonymised; otherwise it is deleted.
  - Add or remove technicians, support, finance and admins, and change their roles. Removed technicians' jobs return to the queue.
  - Remove agents (shows the float to refund).
- **Coverage demand** (`/admin/demand`): "Bring Zynet here" requests from people outside coverage, grouped into roughly 1 km areas, to show where to build next.
- **Hotspot innovations:**
  - Happy-hour prices (set the discount and hours in Settings).
  - Send Wi-Fi as a gift to another number.
  - "Your usual" package suggestion.
  - A free package after every N purchases (loyalty).

## Agent app (`/agent`)

- **Today**: float, today's sales and commission, this week's earnings, and how many of their customers are due in 3 days. A low-float warning appears below KSh 500.
- **Sell Wi-Fi**: pick a package and collect cash. The code shows on screen (printable) and is sent to the buyer by SMS.
- **Renew a customer**: look up by account number or phone first. The agent sees the name, plan, status and paid-until date, with the phone number partly hidden. Credit the cash and the internet switches on automatically.
- **Sign up a customer**: the customer gets an SMS with their account number and sets their own password.
- **My customers**: everyone the agent signed up or renewed, with due-soon customers first and one-tap Call and Renew.
- **Sales and commission**: totals, a daily commission chart and every transaction, for today, 7, 30 or 90 days. Printable.
- **Top up float with M-Pesa**: approve the prompt and the float is credited instantly, with no office visit.

## Technician app (`/tech`)

- Today's numbers: jobs due today, open jobs, jobs done this week with average signal, and devices held.
- **My jobs / Available / Done** tabs. Available is a pool of unassigned jobs; the first technician to tap "Take this job" gets it.
- Every job has Call, Text, WhatsApp and Directions buttons, an antenna alignment meter, and photo and serial completion that activates the customer.
- **"Is the customer online?"**: after installing, check the customer's live connection, IP and current speed from the router.
- **Works with poor signal**: the last jobs list and job details stay readable offline. "On the way" and "arrived" are saved and sent when the signal returns.

## More innovations

- **Never run out (hotspot auto top-up)**: tick it when buying. When the package is almost finished, M-Pesa prompts the buyer to buy it again. The new code is pre-locked to the same device and sent by SMS.
- **Sponsored Wi-Fi**: a local business pays per free package. The Wi-Fi page shows their message, and people get a free package by SMS, one per phone per day. Campaigns stop when the budget is used. The admin sees views, take-up and the amount to invoice.
- **Equipment on instalments**: put a router or outdoor unit on 1 to 24 monthly instalments, with an optional deposit.
  - Instalments are collected automatically from the wallet, including from any leftover payment.
  - If the wallet is short, one SMS reminder goes out per due date.
  - Customers can see their progress and pay early in the app.
  - The admin sees the total owed and who is overdue.

## Going live

See [DEPLOY.md](DEPLOY.md): one server, `docker compose up -d`, automatic HTTPS (Caddy), nightly backups, and addresses for the website, app, admin, agent, tech and Wi-Fi page.

## Portals and sign-in

Each portal has its own address and its own sign-in page:

| Portal | Address | Who |
|---|---|---|
| Admin | `/admin` | owner, admins, support, finance |
| Agent | `/agent` | shops and resellers |
| Technician | `/technician` | field technicians |
| Customer | `/customer` | home internet customers |

Old addresses (`/app`, `/tech`) redirect automatically. One account can open several portals (for example an owner
who is also an agent). The agent and technician portals are phone apps with bottom tabs, like the customer app.

## More admin tools

- **Bank claims** (`/admin/claims`): bank transaction IDs that customers entered and that couldn't be confirmed
  automatically yet. Finance can confirm one after seeing it on the statement (the customer is credited and switched on)
  or decline it with a reason (the customer gets an SMS).
- **Messages** (`/admin/messages`): SMS everyone, active customers, those due in 3 days, expired customers, a site or a
  plan. Ready-made texts for maintenance, outages, renewals and offers.
- **Wi-Fi codes** (`/admin/wifi`): find a hotspot code by its last 4 characters or the buyer's phone, see data used and
  device, free the device lock (new phone) or cancel the code.
- **Reports** (`/admin/reports`): download payments, customers, hotspot sales and agent sales as spreadsheets.
- **Search** at the top of every admin page (press `/`): customers, M-Pesa or bank codes, ticket numbers and Wi-Fi codes.
- **Customer page**: 30-day usage chart, online now with live speed, change plan, send an SMS, message history and bank claims.

## Customer router monitoring (`/admin/routers`)

Every paying customer's router is checked every 3 minutes: **working**, **keeps reconnecting**, **weak signal**,
**offline**, **tower offline** or **not connected yet**, with how long, last seen, signal and reconnections.
- Offline 30 min (settable): the customer gets an SMS with simple checks; staff get an alert.
- Offline 2 h (settable): a repair job opens and goes to the least busy technician; the customer is told.
- 3+ customers on one working tower drop together: one critical "sector" alert.
- 4+ reconnections an hour: "keeps dropping" alert. Signal at or below -75 dBm: "weak signal" alert.
- Alerts clear themselves when the router is back. The customer page shows the router's health too.
- Works with any customer router (from the PPPoE sign-in). Signal readings come from tower access points
  (`network/mikrotik/zynet-cpe-signal.rsc`) and the technician's reading at installation.

## Device scanning (technician app)

Scan QR codes and barcodes (Code 128, Code 39, EAN, Data Matrix) on device labels with the phone camera, on
iPhone and Android, with a "take a photo of the label" fallback and a torch button. Scan from the Devices tab or
straight into the serial fields when completing a job.

## Router setup

- **Admin > Router setup:** download a ready-to-import file for the main router (CCR2004), each tower router and
  each tower antenna, with every value filled in: site token, a WireGuard key pair generated for the site, RADIUS
  secret, SNMP and backup passwords, the server address and the Zynet Wi-Fi login pages. A checklist shows what's
  still needed on the server (RADIUS secret, WireGuard server key and address), and the WireGuard peer to add.
- **Technician app, on each job:** the customer's PPPoE username and password (show, hide, copy), steps for
  MikroTik, TP-Link, Tenda, Huawei/ZTE and other routers, a one-tap MikroTik command, then "Is the customer online?".
