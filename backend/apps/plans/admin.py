from django.contrib import admin

from .models import Plan


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "download_mbps", "upload_mbps", "duration", "price", "is_hotspot", "is_active")
    list_filter = ("is_hotspot", "duration", "is_active")
    prepopulated_fields = {"code": ("name",)}
