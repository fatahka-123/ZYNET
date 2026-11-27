"""
Instant bank verification. Each bank exposes a "look up a transaction by reference" API
(for example Equity's Jenga, KCB Buni, Co-op Bank Connect). Set BANK_VERIFY_URL and BANK_VERIFY_KEY
to an adapter that answers in this shape:

  GET {BANK_VERIFY_URL}?reference=<txn id>   (header: Authorization: Bearer <key>)
  -> {"found": true, "amount": 2000, "credited_to_us": true, "payer_name": "JANE W", "date": "2026-11-27"}

Without it configured, claims are matched from bank webhooks and uploaded statements instead.
"""
import logging
import os

import requests

log = logging.getLogger(__name__)


def verify_with_bank(txn_id):
    url, key = os.environ.get("BANK_VERIFY_URL"), os.environ.get("BANK_VERIFY_KEY", "")
    if not url:
        return None
    try:
        r = requests.get(url, params={"reference": txn_id}, headers={"Authorization": f"Bearer {key}"}, timeout=15)
        r.raise_for_status()
        data = r.json()
    except (requests.RequestException, ValueError):
        log.exception("Bank verification failed")
        return None
    if not data.get("found") or not data.get("credited_to_us"):
        return {"found": False}
    return {"found": True, "amount": data.get("amount"), "payer_name": data.get("payer_name", ""), "raw": data}
