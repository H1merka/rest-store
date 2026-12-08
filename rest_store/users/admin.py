from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import BalanceTransaction, User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("id", "email", "username", "balance", "is_active", "is_staff")
    list_filter = ("is_active", "is_staff")
    search_fields = ("email", "username")
    fieldsets = UserAdmin.fieldsets + (("Баланс", {"fields": ("balance",)}),)


@admin.register(BalanceTransaction)
class BalanceTransactionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "type", "amount", "order", "created_at")
    list_filter = ("type", "created_at")
    search_fields = ("user__email",)
    readonly_fields = [f.name for f in BalanceTransaction._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
