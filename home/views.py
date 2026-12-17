from django.views.generic import TemplateView

from products.models import Category, Product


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


class ContactView(TemplateView):
    template_name = "home/contact.html"
