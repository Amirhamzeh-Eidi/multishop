from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import DetailView, ListView

from accounts.models import Address
from carts.models import Cart
from orders import models, services


class CheckoutView(LoginRequiredMixin, View):
    def post(self, request, *args, **kwargs):
        next_url = request.META.get("HTTP_REFERER") or "/"
        if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
            next_url = "/"

        address_id = request.POST.get("address_id", "")
        cart_id = request.POST.get("cart_id", "")
        if not (address_id.isdigit() and cart_id.isdigit()):
            messages.error(request, "Invalid input.")
            return redirect(next_url)

        address = get_object_or_404(Address, id=address_id, user=request.user)
        cart = get_object_or_404(Cart, id=cart_id, user=request.user)
        try:

            services.validate_cart(cart, request.user)
            services.recalculate_price(cart)
            services.check_stock(cart)
            order = services.create_order(cart, request.user, address)
        except ValidationError as e:

            messages.error(request, services._get_validation_message(e))
            return redirect(next_url)
        except Exception:

            messages.error(request, "Could not place order.")
            return redirect(next_url)

        messages.success(request, "Order placed successfully.")
        return redirect("orders:order_detail", pk=order.id)


class OrderListView(LoginRequiredMixin, ListView):
    model = models.Order
    template_name = "orders/order_list.html"
    context_object_name = "orders"

    def get_queryset(self):
        return (
            models.Order.objects.filter(user=self.request.user)
            .prefetch_related("orderitem_set")
            .order_by("-created_at")
        )


class OrderDetailView(LoginRequiredMixin, DetailView):
    model = models.Order
    template_name = "orders/order_detail.html"
    context_object_name = "order"

    def get_queryset(self):
        return models.Order.objects.filter(user=self.request.user).prefetch_related(
            "orderitem_set__variant__product__images",
            "orderitem_set__variant__variant_attributes__attribute",
            "orderitem_set__variant__variant_attributes__value",
        )