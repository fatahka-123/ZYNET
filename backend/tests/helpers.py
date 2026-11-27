from decimal import Decimal

from apps.accounts.models import User
from apps.customers.models import Customer
from apps.plans.models import Plan


def make_plan(code="basic-month", price=1500, down=10, up=3, duration="month", hotspot=False):
    return Plan.objects.create(name=code.title(), code=code, download_mbps=down, upload_mbps=up,
                               duration=duration, price=Decimal(price), is_hotspot=hotspot)


def make_customer(phone="0712345678", name="Jane Wanjiku", wallet=0):
    from apps.customers.models import normalize_phone

    phone = normalize_phone(phone)
    user = User.objects.create_user(username=phone, phone=phone, password="Str0ng-pass-123")
    c = Customer.objects.create(user=user, full_name=name, phone=phone)
    if wallet:
        c.wallet_balance = Decimal(wallet)
        c.save()
    return c
