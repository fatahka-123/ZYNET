from django.contrib import admin

from .models import Customer, WalletEntry


class WalletEntryInline(admin.TabularInline):
    model = WalletEntry
    extra = 0
    can_delete = False
    readonly_fields = ("created_at", "kind", "amount", "balance_after", "reference")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("account_number", "full_name", "phone", "wallet_balance", "auto_renew", "created_at")
    search_fields = ("account_number", "full_name", "phone", "email")
    readonly_fields = ("account_number", "wallet_balance", "referral_code")
    inlines = [WalletEntryInline]
