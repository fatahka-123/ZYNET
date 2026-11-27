from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.test import TestCase
from django.utils import timezone

from apps.billing.models import Subscription
from apps.billing.services import (activate_from_wallet, apply_upgrade, expire_subscriptions,
                                   get_or_create_subscription, purchase_period, schedule_downgrade, upgrade_quote)
from apps.network.models import RadiusAction
from apps.notifications.models import Notification
from apps.notifications.services import send_billing_reminders

from .helpers import make_customer, make_plan

NAIROBI = ZoneInfo("Africa/Nairobi")


class BillingTests(TestCase):
    def setUp(self):
        self.basic = make_plan("basic-month", 1500, down=10)
        self.premium = make_plan("premium-month", 2500, down=40)
        self.customer = make_customer(wallet=1500)
        self.now = datetime(2026, 11, 27, 10, 0, tzinfo=NAIROBI)

    def test_upgrade_proration_matches_the_plan_example(self):
        sub = purchase_period(self.customer, self.basic, now=self.now - timedelta(days=12))
        quote = upgrade_quote(sub, self.premium, now=self.now)  # 18 of 30 days left
        self.assertEqual(quote["amount_to_pay"], Decimal("600"))
        self.assertEqual(round(quote["unused_credit"]), 900)

    def test_upgrade_keeps_renewal_date_and_changes_speed_live(self):
        sub = purchase_period(self.customer, self.basic, now=self.now - timedelta(days=12))
        expiry = sub.expires_at
        self.customer.adjust_wallet(600, "payment")
        apply_upgrade(sub, self.premium, now=self.now)
        sub.refresh_from_db()
        self.assertEqual(sub.plan, self.premium)
        self.assertEqual(sub.expires_at, expiry)
        self.assertTrue(RadiusAction.objects.filter(action="coa", payload__rate_limit="3M/40M").exists())

    def test_early_payment_keeps_remaining_days(self):
        sub = purchase_period(self.customer, self.basic, now=self.now)
        first_expiry = sub.expires_at
        self.customer.adjust_wallet(1500, "payment")
        purchase_period(self.customer, self.basic, now=self.now + timedelta(days=20))
        sub.refresh_from_db()
        self.assertEqual(sub.expires_at, first_expiry + timedelta(days=30))

    def test_prepaying_three_months(self):
        get_or_create_subscription(self.customer, self.basic)
        self.customer.adjust_wallet(3000, "payment")
        self.assertEqual(activate_from_wallet(self.customer, self.basic, now=self.now), 3)

    def test_downgrade_waits_for_renewal(self):
        self.customer.adjust_wallet(1000, "payment")
        sub = purchase_period(self.customer, self.premium, now=self.now)
        schedule_downgrade(sub, self.basic)
        self.customer.adjust_wallet(1500, "payment")
        expire_subscriptions(now=sub.expires_at + timedelta(minutes=1))
        sub.refresh_from_db()
        self.assertEqual(sub.plan, self.basic)
        self.assertEqual(sub.status, "active")

    def test_expiry_grace_then_cut_off(self):
        sub = purchase_period(self.customer, self.basic, now=self.now)
        expire_subscriptions(now=sub.expires_at + timedelta(minutes=1))
        sub.refresh_from_db()
        self.assertEqual(sub.status, "grace")
        expire_subscriptions(now=sub.expires_at + timedelta(hours=7))
        sub.refresh_from_db()
        self.assertEqual(sub.status, "expired")
        self.assertTrue(RadiusAction.objects.filter(action="disable", username=sub.pppoe_username).exists())
        self.assertTrue(Notification.objects.filter(kind="expired").exists())

    def test_auto_renew_from_wallet(self):
        sub = purchase_period(self.customer, self.basic, now=self.now)
        self.customer.adjust_wallet(1500, "payment")
        counts = expire_subscriptions(now=sub.expires_at + timedelta(minutes=1))
        self.assertEqual(counts["renewed"], 1)

    def test_reminder_two_days_before_sent_once(self):
        sub = purchase_period(self.customer, self.basic, now=self.now)
        two_days_before = sub.expires_at - timedelta(days=2) + timedelta(minutes=10)
        two_days_before = two_days_before.replace(hour=10)
        self.assertEqual(send_billing_reminders(now=two_days_before), 1)
        self.assertEqual(send_billing_reminders(now=two_days_before + timedelta(minutes=30)), 0)
        n = Notification.objects.get(kind="reminder_due_soon")
        self.assertIn(self.customer.account_number, n.body)
        self.assertIn("1,500", n.body)

    def test_no_reminder_too_early_or_at_night_or_if_wallet_covers(self):
        sub = purchase_period(self.customer, self.basic, now=self.now)
        self.assertEqual(send_billing_reminders(now=sub.expires_at - timedelta(days=5)), 0)
        night = (sub.expires_at - timedelta(days=1)).astimezone(NAIROBI).replace(hour=23)
        self.assertEqual(send_billing_reminders(now=night), 0)
        self.customer.adjust_wallet(1500, "payment")
        day = (sub.expires_at - timedelta(days=1)).astimezone(NAIROBI).replace(hour=11)
        self.assertEqual(send_billing_reminders(now=day), 0)

    def test_wallet_cannot_go_negative(self):
        with self.assertRaises(ValueError):
            self.customer.adjust_wallet(-5000, "plan")
