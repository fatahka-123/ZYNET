import logging

import requests
from django.conf import settings

log = logging.getLogger(__name__)


class ConsoleBackend:
    """Development: print instead of sending."""

    def send(self, phone, message):
        log.info("SMS to %s: %s", phone, message)
        return True


class AfricasTalkingBackend:
    """SMS through Africa's Talking. Set AT_USERNAME, AT_API_KEY and optionally AT_SENDER_ID."""

    URL = "https://api.africastalking.com/version1/messaging"

    def send(self, phone, message):
        import os

        resp = requests.post(
            self.URL,
            headers={"apiKey": os.environ["AT_API_KEY"], "Accept": "application/json"},
            data={
                "username": os.environ["AT_USERNAME"],
                "to": "+" + phone,
                "message": message,
                **({"from": os.environ["AT_SENDER_ID"]} if os.environ.get("AT_SENDER_ID") else {}),
            },
            timeout=15,
        )
        resp.raise_for_status()
        return True


def send_whatsapp(phone, message):
    """WhatsApp Business Cloud API. Needs WHATSAPP_TOKEN and WHATSAPP_PHONE_ID; logs instead if unset."""
    import os

    token, phone_id = os.environ.get("WHATSAPP_TOKEN"), os.environ.get("WHATSAPP_PHONE_ID")
    if not token or not phone_id:
        log.info("WhatsApp to %s: %s", phone, message)
        return True
    r = requests.post(
        f"https://graph.facebook.com/v21.0/{phone_id}/messages",
        headers={"Authorization": f"Bearer {token}"},
        json={"messaging_product": "whatsapp", "to": phone, "type": "text", "text": {"body": message[:4000]}},
        timeout=15,
    )
    r.raise_for_status()
    return True


def send_push(subscription, title, message):
    """Web Push to an installed Zynet app. Needs VAPID_PRIVATE_KEY and pywebpush; logs instead if unset."""
    import json
    import os

    key = os.environ.get("VAPID_PRIVATE_KEY")
    try:
        from pywebpush import webpush
    except ImportError:
        webpush = None
    if not key or webpush is None:
        log.info("Push to %s: %s", subscription.customer_id, message)
        return True
    webpush(
        subscription_info={"endpoint": subscription.endpoint, "keys": {"p256dh": subscription.p256dh, "auth": subscription.auth}},
        data=json.dumps({"title": title, "body": message}),
        vapid_private_key=key,
        vapid_claims={"sub": os.environ.get("VAPID_CONTACT", "mailto:support@zynet.co.ke")},
        timeout=10,
    )
    return True
