from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.db.models import Prefetch, F, FloatField
from django.db.models.functions import Round
from django.shortcuts import get_object_or_404, redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import DetailView

from products.models import ProductVariant
from . import models, services
from accounts.models import Address
class CartDetailView(LoginRequiredMixin, DetailView):
    model = models.Cart
    def get_object(self, queryset=None):
        cart, _ = self.model.objects.get_or_create(user=self.request.user)
        cart = self.model.objects.prefetch_related(
            Prefetch(
                "items",
                queryset=models.CartItem.objects.select_related(
                    "variant",
                    "variant__product",
                ).prefetch_related(
                    "variant__variant_attributes__attribute",
                    "variant__variant_attributes__value",
                ).annotate(
                    line_total=Round(
                        F("quantity") * F("variant__price"),
                        precision=2,
                        output_field=FloatField(),
                    )
                ),
            )
        ).get(pk=cart.pk)
        cart.total = sum((Decimal(str(item.line_total)) for item in cart.items.all()), Decimal("0.00"))
        cart.shipping = services.shipping_cost()
        cart.grand_total = cart.total + cart.shipping
        return cart
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        default_address = Address.objects.filter(user=self.request.user, is_default=True).first()
        if default_address:
            context["default_address"] = default_address
        return context
class ManageCartItemView(LoginRequiredMixin, View):
    def post(self, request, *args, **kwargs):
        next_url = request.META.get("HTTP_REFERER") or "/"
        if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
            next_url = "/"
        action = request.POST.get("action")
        if not action:
            messages.error(request, "Invalid input.")
            return redirect(next_url)
        variant_id = request.POST.get("variant_id", "")
        if not (variant_id.isdigit()):
            messages.error(request, "Invalid input.")
            return redirect(next_url)

        variant = get_object_or_404(ProductVariant, id=int(variant_id))
        cart, _ = models.Cart.objects.get_or_create(user=request.user)
        try:
            services.manage_cart_items(action=action, cart=cart, variant=variant)
            messages.success(request, "Cart updated.")
        except ValidationError as e:
            messages.error(request, e.messages[0])
        return redirect(next_url)

