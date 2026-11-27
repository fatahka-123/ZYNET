from django.contrib import admin, messages

from apps.customers.models import Customer

from .matching import process_payment
from .models import Payment, PaymentRequest, RawCallback


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("received_at", "provider", "provider_txn_id", "amount", "payer_phone", "reference", "customer", "status", "match_method")
    list_filter = ("status", "provider", "match_method")
    search_fields = ("provider_txn_id", "payer_phone", "reference", "payer_name", "customer__account_number")
    readonly_fields = [f.name for f in Payment._meta.fields]
    actions = ["assign_to_account_in_note"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Assign unmatched payment to account number typed in its note (e.g. ZN1042)")
    def assign_to_account_in_note(self, request, queryset):
        for p in queryset.filter(status=Payment.Status.UNMATCHED):
            c = Customer.objects.filter(account_number__iexact=p.note.strip()).first()
            if c:
                process_payment(p.pk, assigned_customer=c, actor=request.user)
                messages.success(request, f"{p} assigned to {c.account_number}")


@admin.register(PaymentRequest)
class PaymentRequestAdmin(admin.ModelAdmin):
    list_display = ("created_at", "purpose", "customer", "phone", "amount", "status")
    list_filter = ("purpose", "status")


@admin.register(RawCallback)
class RawCallbackAdmin(admin.ModelAdmin):
    list_display = ("received_at", "provider", "ip", "accepted", "error")
    list_filter = ("provider", "accepted")
