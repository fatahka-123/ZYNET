# Zynet backend

Django + Django REST Framework, PostgreSQL, Redis + Celery. See the root README to run it, and
`docs/FEATURES.md` for the feature map.

| App | Responsibility |
|---|---|
| `accounts` | Users and roles |
| `customers` | Customers, account numbers (ZN…), wallets, customer APIs, OTP sign-in |
| `plans` | Speed tiers and durations |
| `billing` | Subscriptions, activation, expiry, upgrades, borrow-a-day, pause, off-peak boost, referrals |
| `payments` | M-Pesa STK/C2B, bank and card webhooks, matching engine, reconciliation |
| `hotspot` | Vouchers, coupons, roaming |
| `network` | Sites, RADIUS backends, heartbeat, incidents and credits, Network Doctor, coverage, usage |
| `notifications` | SMS, WhatsApp, push; reminders |
| `support` | Tickets, safe photo uploads |
| `operations` | Installation jobs, devices/inventory, site checks, managed Wi-Fi (GenieACS) |
| `agents` | Agent float, sales and commissions |
| `assistant` | Zyra AI assistant (Claude + rules fallback) |
| `channels` | USSD and WhatsApp |
| `staff` | Admin dashboard API, demo seeder |
| `audit` | Append-only audit log, security headers |

Scheduled jobs (Celery beat): expiry every 5 min, reminders every 30 min, offline-site detection every
minute, pause resumption, off-peak boost at 01:00/06:00, usage import hourly, STK reconciliation.

Tests: `DJANGO_DEBUG=true python manage.py test tests`
