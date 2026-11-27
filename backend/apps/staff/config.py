"""cfg() returns the current business settings (one database row, created on first use)."""
from django.conf import settings


def cfg():
    from .models import BusinessSettings

    obj, _ = BusinessSettings.objects.get_or_create(pk=1, defaults={
        "brand_name": settings.ISP["BRAND_NAME"],
        "grace_hours": settings.ISP["GRACE_HOURS"],
        "reminder_days_before": settings.ISP["REMINDER_DAYS_BEFORE"],
    })
    if not obj.paybill_number:
        obj.paybill_number = settings.ISP["PAYBILL_NUMBER"]
    return obj
