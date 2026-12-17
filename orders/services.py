from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, FloatField
from django.db.models.functions import Round

from carts.services import shipping_cost
from orders import models
from products.models import ProductVariant


def _get_validation_message(error, default="Could not place order."):

    if hasattr(error, "message_dict") and error.message_dict:
        first = next(iter(error.message_dict.values()))
        if isinstance(first, (list, tuple)) and first:
            return str(first[0])
        return str(first)
    if hasattr(error, "messages") and error.messages:
        return str(error.messages[0])
    return default


def validate_cart(cart, user):

    if cart.user_id != user.id:
        raise ValidationError("This cart is not yours.")
    items = cart.items.select_related("variant", "variant__product").all()
    if not items.exists():
        raise ValidationError("Your cart is empty.")
    seen_variant_ids = set()
    for item in items:
        if item.variant_id in seen_variant_ids:
            raise ValidationError("Duplicate cart item detected.")
        seen_variant_ids.add(item.variant_id)
        if item.quantity < 1:
            raise ValidationError("Invalid item quantity.")
        if item.variant.stock <= 0 or item.quantity > item.variant.stock:
            raise ValidationError("Not enough stock for an item in your cart.")
        if not item.variant.product.is_active:
            raise ValidationError("An item in your cart is not available.")


def recalculate_price(cart):

    items = cart.items.select_related("variant").annotate(
        line_total=Round(F("quantity") * F("variant__price"), precision=2, output_field=FloatField())
    )
    cart.total = sum((Decimal(str(item.line_total)) for item in items), Decimal("0.00"))
    cart.shipping = shipping_cost()
    cart.grand_total = cart.total + cart.shipping
    cart._priced_items = list(items)


def check_stock(cart):

    items = cart.items.select_related("variant", "variant__product").all()
    for item in items:
        if item.variant.stock <= 0 or item.variant.stock < item.quantity:
            raise ValidationError("Not enough stock for an item in your cart.")
        if not item.variant.product.is_active:
            raise ValidationError("An item in your cart is not available.")


def create_order(cart, user, address):

    with transaction.atomic():
        items = list(
            cart.items.select_related("variant", "variant__product").select_for_update().all()
        )
        if not items:
            raise ValidationError("Your cart is empty.")

        subtotal = Decimal("0.00")
        for item in items:
            variant = ProductVariant.objects.select_for_update().get(pk=item.variant_id)
            if not variant.product.is_active:
                raise ValidationError("An item in your cart is not available.")
            if item.quantity < 1 or variant.stock <= 0 or item.quantity > variant.stock:
                raise ValidationError("Not enough stock for an item in your cart.")
            subtotal += (variant.price * item.quantity)

        shipping = shipping_cost()
        order = models.Order.objects.create(
            user=user,
            subtotal=subtotal.quantize(Decimal("0.01")),
            total=(subtotal + shipping).quantize(Decimal("0.01")),
            shipping_cost=shipping,
            address=address.full_addres(),
        )

        for item in items:
            variant = ProductVariant.objects.select_for_update().get(pk=item.variant_id)
            line_total = (variant.price * item.quantity).quantize(Decimal("0.01"))
            models.OrderItem.objects.create(
                order=order,
                variant=variant,
                variant_price=variant.price,
                quantity=item.quantity,
                line_total=line_total,
            )
            variant.decrease_stock(item.quantity)

        cart.items.all().delete()
        return order

