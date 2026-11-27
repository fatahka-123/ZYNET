from django.contrib import admin

from .models import Ticket, TicketMessage, TicketPhoto


class PhotoInline(admin.TabularInline):
    model = TicketPhoto
    extra = 0
    readonly_fields = ("image", "width", "height", "uploaded_at")


class MessageInline(admin.TabularInline):
    model = TicketMessage
    extra = 1


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "category", "status", "priority", "assigned_to", "created_at")
    list_filter = ("status", "category", "priority")
    search_fields = ("customer__account_number", "description")
    inlines = [PhotoInline, MessageInline]
