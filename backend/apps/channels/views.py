"""
No-app channels:
- USSD (Africa's Talking format): works on any phone, even with no data.
- WhatsApp (Cloud API webhook): the same AI assistant as the app.
"""
import hashlib
import hmac
import json
import os

from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny

from apps.assistant.engine import reply as assistant_reply
from apps.billing.models import Subscription
from apps.customers.models import Customer, normalize_phone
from apps.notifications.backends import send_whatsapp
from apps.payments.models import PaymentRequest
from apps.payments.services import start_customer_payment, start_hotspot_purchase
from apps.plans.models import Plan
from apps.support.models import Ticket

from django.conf import settings
from django.utils import timezone


def _ussd(text):
    return HttpResponse(text, content_type="text/plain")


def _ussd_allowed(request):
    allowed = [ip.strip() for ip in os.environ.get("USSD_ALLOWED_IPS", "").split(",") if ip.strip()]
    return not allowed or request.META.get("REMOTE_ADDR") in allowed


@csrf_exempt
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([])
def ussd(request):
    if not _ussd_allowed(request):
        return HttpResponse(status=403)
    phone = normalize_phone(request.data.get("phoneNumber", ""))
    steps = [s for s in (request.data.get("text") or "").split("*") if s != ""]
    customer = Customer.objects.filter(phone=phone).first() if phone else None
    from apps.staff.config import cfg

    brand = cfg().brand_name

    if not steps:
        menu = f"CON Karibu {brand}\n1. Balance & expiry\n2. Renew plan\n3. Buy hotspot Wi-Fi\n4. Report a problem\n5. My account number"
        return _ussd(menu)
    choice = steps[0]

    if choice == "3":
        plans = list(Plan.objects.filter(is_active=True, is_hotspot=True)[:5])
        if len(steps) == 1:
            return _ussd("CON Choose Wi-Fi package\n" + "\n".join(f"{i+1}. {p.name} KSh {p.price:,.0f}" for i, p in enumerate(plans)))
        try:
            plan = plans[int(steps[1]) - 1]
        except (ValueError, IndexError):
            return _ussd("END Invalid choice.")
        req = start_hotspot_purchase(phone, plan)
        if req.status == PaymentRequest.Status.FAILED:
            return _ussd("END M-Pesa is busy. Please try again.")
        return _ussd(f"END Enter your M-Pesa PIN to pay KSh {req.amount:,.0f}. Your Wi-Fi code will come by SMS.")

    if customer is None:
        return _ussd(f"END This number is not registered with {brand}. Visit zynet.co.ke or call us to join.")
    sub = Subscription.objects.filter(customer=customer).select_related("plan").first()

    if choice == "1":
        if not sub or not sub.expires_at:
            return _ussd(f"END No active plan. Wallet KSh {customer.wallet_balance:,.0f}.")
        return _ussd(f"END {sub.plan.name}: {sub.get_status_display()}\nUntil {timezone.localtime(sub.expires_at):%d %b %H:%M}\n"
                     f"Wallet KSh {customer.wallet_balance:,.0f}")
    if choice == "2":
        if not sub:
            return _ussd("END Choose a plan in the Zynet app first.")
        if len(steps) == 1:
            return _ussd(f"CON Renew {sub.plan.name} for KSh {sub.plan.price:,.0f}?\n1. Yes, send M-Pesa prompt\n2. Cancel")
        if steps[1] != "1":
            return _ussd("END Cancelled.")
        outcome, req = start_customer_payment(customer, "subscription", plan=sub.scheduled_plan or sub.plan)
        if outcome == "done":
            return _ussd("END Renewed from your wallet. Enjoy!")
        if outcome == "failed":
            return _ussd("END M-Pesa is busy. Please try again.")
        return _ussd("END Check your phone and enter your M-Pesa PIN.")
    if choice == "4":
        if len(steps) == 1:
            return _ussd("CON What's wrong?\n1. No internet\n2. Slow internet\n3. Equipment problem\n4. Billing")
        cat = {"1": "no_internet", "2": "slow", "3": "equipment", "4": "billing"}.get(steps[1], "other")
        t = Ticket.objects.create(customer=customer, category=cat, description="Reported via USSD")
        return _ussd(f"END Ticket #{t.pk} opened. We'll SMS you with updates.")
    if choice == "5":
        return _ussd(f"END Account: {customer.account_number}\nPaybill: {cfg().paybill_number}")
    return _ussd("END Invalid choice.")


@csrf_exempt
@api_view(["GET", "POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([])
def whatsapp(request):
    if request.method == "GET":  # Meta webhook verification
        if request.GET.get("hub.verify_token") and hmac.compare_digest(
            request.GET.get("hub.verify_token"), os.environ.get("WHATSAPP_VERIFY_TOKEN", "change-me-verify")
        ):
            return HttpResponse(request.GET.get("hub.challenge", ""), content_type="text/plain")
        return HttpResponse(status=403)

    secret = os.environ.get("WHATSAPP_APP_SECRET", "")
    sig = request.headers.get("X-Hub-Signature-256", "").removeprefix("sha256=")
    expected = hmac.new(secret.encode(), request.body, hashlib.sha256).hexdigest()
    if not secret or not hmac.compare_digest(expected, sig):
        return HttpResponse(status=401)
    try:
        body = json.loads(request.body)
        msgs = body["entry"][0]["changes"][0]["value"].get("messages", [])
    except (ValueError, KeyError, IndexError):
        return HttpResponse(status=200)
    for m in msgs:
        phone = normalize_phone(m.get("from", ""))
        text = (m.get("text") or {}).get("body", "")
        customer = Customer.objects.filter(phone=phone).first() if phone else None
        if not customer:
            send_whatsapp(m.get("from", ""), "Karibu Zynet! This number isn't registered yet. Join at zynet.co.ke")
            continue
        answer = assistant_reply(customer, text, channel="whatsapp")
        send_whatsapp(customer.phone, answer["reply"])
    return HttpResponse(status=200)
