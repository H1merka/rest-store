from django.contrib import admin

from .models import Cart, CartProduct


class CartProductInline(admin.TabularInline):
    model = CartProduct
    extra = 0
    can_delete = False
    readonly_fields = ("product", "quantity")


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ("id", "user")
    search_fields = ("user__email",)
    readonly_fields = ("user",)
    inlines = [CartProductInline]

    def has_add_permission(self, request):
        return False
