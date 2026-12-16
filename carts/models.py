from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models

from accounts.models import User
from products.models import Product, ProductVariant


# Create your models here.
class Cart(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="cart")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    def __str__(self) -> str:
        return f"{self.user.phone}"
    class Meta:
        constraints = [
            models.UniqueConstraint("user", name="unique_cart_per_user"),
        ]
class CartItem(models.Model):
    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE)
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["cart", "variant"], name="unique_cart_variant"),
        ]

    def __str__(self) -> str:
        return f"{self.variant.product.name}, stock: {self.variant.stock}"

    def clean(self) -> None:
        if self.quantity > self.variant.stock:
            raise ValidationError("quantity must be less than or equal to stock")
        if self.variant.stock <= 0:
            raise ValidationError("this variant is empty")
        if not self.variant.product.is_active:
            raise ValidationError("this product is not active")
        if self.quantity < 1:
            raise ValidationError("quantity must be greater than 0")

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)


class ShippingPrice(models.Model):
    cost = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("10.00"))

    class Meta:
        verbose_name = "Shipping price"
        verbose_name_plural = "Shipping price"

    def __str__(self) -> str:
        return f"${self.cost}"

