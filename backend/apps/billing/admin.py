from django.contrib import admin

from .models import Subscription


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("customer", "plan", "status", "expires_at", "scheduled_plan")
    list_filter = ("status", "plan")
    search_fields = ("customer__account_number", "customer__full_name", "pppoe_username")
    exclude = ("pppoe_password",)
