import hashlib
import hmac

from django.conf import settings


def valid_hmac(secret, body: bytes, signature: str, algo=hashlib.sha256):
    if not signature:
        return False
    expected = hmac.new(secret.encode(), body, algo).hexdigest()
    return hmac.compare_digest(expected, signature.strip().lower())


def mpesa_request_allowed(request, token):
    """Callback must use the secret path token and, when configured, come from Safaricom's IPs."""
    if not hmac.compare_digest(token, settings.MPESA["CALLBACK_TOKEN"]):
        return False
    allowed = settings.MPESA["ALLOWED_IPS"]
    return not allowed or request.META.get("REMOTE_ADDR") in allowed
