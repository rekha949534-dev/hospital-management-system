
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Customer


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("Account Information", {
            "fields": ("role", "customer")
        }),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Account Information", {
            "fields": ("role", "customer")
        }),
    )

    list_display = (
        "username",
        "email",
        "role",
        "customer",
        "is_active",
        "is_staff",
    )


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = (
        "customer_name",
        "product",
        "license_type",
        "license_status",
        "license_expiry_date",
    )

    list_filter = (
        "product",
        "license_type",
        "license_status",
    )

    search_fields = (
        "customer_name",
        "phone",
        "email",
    )
