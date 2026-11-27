from django.contrib import admin

from .models import Coupon, CouponRedemption, Voucher


@admin.register(Voucher)
class VoucherAdmin(admin.ModelAdmin):
    list_display = ("code_hint", "plan", "status", "buyer_phone", "sold_via", "activated_at", "expires_at")
    list_filter = ("status", "plan", "sold_via")
    search_fields = ("code_hint", "buyer_phone")
    readonly_fields = ("code_hash",)


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ("code", "kind", "value", "used_count", "max_uses", "valid_until", "is_active")
    list_filter = ("kind", "is_active")


admin.site.register(CouponRedemption)
