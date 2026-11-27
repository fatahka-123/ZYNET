"""Safaricom Daraja client: STK Push, STK status query and callback parsing."""
import base64
from datetime import datetime

import requests
from django.conf import settings
from django.core.cache import cache

URLS = {"sandbox": "https://sandbox.safaricom.co.ke", "production": "https://api.safaricom.co.ke"}


class DarajaError(Exception):
    pass


class DarajaClient:
    def __init__(self):
        self.cfg = settings.MPESA
        self.base = URLS[self.cfg["ENV"]]

    def _token(self):
        token = cache.get("daraja_token")
        if token:
            return token
        resp = requests.get(
            f"{self.base}/oauth/v1/generate?grant_type=client_credentials",
            auth=(self.cfg["CONSUMER_KEY"], self.cfg["CONSUMER_SECRET"]),
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        cache.set("daraja_token", data["access_token"], int(data.get("expires_in", 3599)) - 60)
        return data["access_token"]

    def _password(self, timestamp):
        raw = f"{self.cfg['SHORTCODE']}{self.cfg['PASSKEY']}{timestamp}"
        return base64.b64encode(raw.encode()).decode()

    def stk_push(self, phone, amount, account_reference, description):
        ts = datetime.now().strftime("%Y%m%d%H%M%S")
        body = {
            "BusinessShortCode": self.cfg["SHORTCODE"],
            "Password": self._password(ts),
            "Timestamp": ts,
            "TransactionType": "CustomerPayBillOnline",
            "Amount": int(amount),
            "PartyA": phone,
            "PartyB": self.cfg["SHORTCODE"],
            "PhoneNumber": phone,
            "CallBackURL": f"{self.cfg['CALLBACK_BASE_URL']}/api/payments/mpesa/stk/callback/{self.cfg['CALLBACK_TOKEN']}/",
            "AccountReference": account_reference[:12],
            "TransactionDesc": description[:13],
        }
        resp = requests.post(
            f"{self.base}/mpesa/stkpush/v1/processrequest",
            json=body,
            headers={"Authorization": f"Bearer {self._token()}"},
            timeout=30,
        )
        data = resp.json()
        if resp.status_code != 200 or str(data.get("ResponseCode")) != "0":
            raise DarajaError(data.get("errorMessage") or data.get("ResponseDescription") or "STK push failed")
        return data["CheckoutRequestID"]

    def stk_query(self, checkout_id):
        ts = datetime.now().strftime("%Y%m%d%H%M%S")
        resp = requests.post(
            f"{self.base}/mpesa/stkpushquery/v1/query",
            json={
                "BusinessShortCode": self.cfg["SHORTCODE"],
                "Password": self._password(ts),
                "Timestamp": ts,
                "CheckoutRequestID": checkout_id,
            },
            headers={"Authorization": f"Bearer {self._token()}"},
            timeout=30,
        )
        return resp.json()


def parse_stk_callback(body):
    cb = body["Body"]["stkCallback"]
    items = {i["Name"]: i.get("Value") for i in cb.get("CallbackMetadata", {}).get("Item", [])}
    return {
        "checkout_id": cb["CheckoutRequestID"],
        "result_code": int(cb["ResultCode"]),
        "result_desc": cb.get("ResultDesc", ""),
        "amount": items.get("Amount"),
        "receipt": items.get("MpesaReceiptNumber"),
        "phone": str(items.get("PhoneNumber", "")),
    }


def parse_c2b(body):
    name = " ".join(filter(None, [body.get("FirstName"), body.get("MiddleName"), body.get("LastName")]))
    return {
        "txn_id": body["TransID"],
        "amount": body["TransAmount"],
        "phone": str(body.get("MSISDN", "")),
        "reference": body.get("BillRefNumber", ""),
        "name": name,
    }
