from django.contrib import admin

from carts.models import CartItem, Cart, ShippingPrice

# Register your models here.
admin.site.register(CartItem)
class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 1
@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    inlines = [CartItemInline]


@admin.register(ShippingPrice)
class ShippingPriceAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
