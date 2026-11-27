from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class ISPUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("ISP", {"fields": ("role", "phone")}),)
    list_display = ("username", "phone", "role", "is_active", "last_login")
    list_filter = ("role", "is_active")
