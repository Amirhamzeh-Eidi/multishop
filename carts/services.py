from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from . import models


def manage_cart_items(*, cart, variant, action):
    with transaction.atomic():
        if action == "increase":
                cart_item = models.CartItem.objects.filter(cart=cart, variant=variant).select_for_update().first()
                if cart_item is None:
                    cart_item = models.CartItem(cart=cart, variant=variant, quantity=0)
                new_quantity = cart_item.quantity + 1
                if new_quantity > variant.stock:
                    raise ValidationError("Not enough stock.")
                if new_quantity < 1:
                    raise ValidationError("Quantity must be at least 1.")

                cart_item.quantity = new_quantity
                try:
                    cart_item.save()
                except IntegrityError:
                    raise ValidationError("Could not add item to cart. Please try again.")
        if action == "decrease":
                cart_item = models.CartItem.objects.filter(cart=cart, variant=variant).select_for_update().first()
                if cart_item is None:
                    raise ValidationError("first add item to cart.")
                new_quantity = cart_item.quantity - 1
                if new_quantity < 1:
                    cart_item.delete()
                    return
                cart_item.quantity = new_quantity
                try:
                    cart_item.save()
                except IntegrityError:
                    raise ValidationError("Could not add item to cart. Please try again.")
        if action == "remove":
            cart_item = models.CartItem.objects.filter(cart=cart, variant=variant).select_for_update().first()
            if cart_item is None:
                raise ValidationError("first add item to cart.")
            cart_item.delete()


def shipping_cost() -> Decimal:
    obj, _ = models.ShippingPrice.objects.get_or_create(pk=1)
    return obj.cost