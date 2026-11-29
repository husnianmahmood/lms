from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = (
        "username",
        "email",
        "first_name",
        "last_name",
        "role",
        "is_staff",
        "is_active",
    )
    list_filter = ("role", "is_staff", "is_superuser", "is_active")
    search_fields = ("username", "email", "first_name", "last_name")
    ordering = ("username",)

    # Edit-user page: add a "LMS Role" section after the built-in sections
    fieldsets = UserAdmin.fieldsets + (
        ("LMS Role", {"fields": ("role",)}),
    )

    # Add-user page: same section, so role can be set at creation time
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("LMS Role", {"fields": ("role",)}),
    )