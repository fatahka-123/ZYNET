from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("created_at", "customer", "kind", "channel", "status")
    list_filter = ("kind", "channel", "status")
    search_fields = ("customer__account_number", "body")
