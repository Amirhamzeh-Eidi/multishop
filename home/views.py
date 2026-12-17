from django.contrib import messages
from django.urls import reverse_lazy
from django.views.generic import FormView, TemplateView

from products.models import Category, Product
from .forms import ContactForm


class HomeView(TemplateView):
    template_name = "home/index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["categories"] = Category.objects.filter(is_active=True, parent__isnull=True).order_by("name")[:8]
        context["recent_products"] = (
            Product.objects.filter(is_active=True)
            .select_related("category")
            .prefetch_related("images")
            .order_by("-created_at")[:8]
        )
        return context


class ContactView(FormView):
    template_name = "home/contact.html"
    form_class = ContactForm
    success_url = reverse_lazy("home:contact")

    def form_valid(self, form):
        form.save()
        messages.success(self.request, "Your message has been sent.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return super().form_invalid(form)
