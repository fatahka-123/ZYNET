from django.contrib import admin

from .models import Incident, RadiusAction, Site, UsageRecord


@admin.register(Site)
class SiteAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "is_online", "current_load_mbps", "capacity_mbps", "power_source", "last_seen")
    readonly_fields = ("heartbeat_token",)


@admin.register(Incident)
class IncidentAdmin(admin.ModelAdmin):
    list_display = ("title", "status", "severity", "started_at", "resolved_at", "credited_hours")


@admin.register(RadiusAction)
class RadiusActionAdmin(admin.ModelAdmin):
    list_display = ("at", "username", "action", "ok")
    search_fields = ("username",)


admin.site.register(UsageRecord)
