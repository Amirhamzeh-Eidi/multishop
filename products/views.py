from django.shortcuts import get_object_or_404, redirect

from accounts.models import User
from . import models
from django.views.generic import DetailView
from django.views import View
# Create your views here.
class ProductDetailView(DetailView):
    model = models.Product

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        attributes = {}
        product = self.object
        variants = product.variants.all()
        for variant in variants:
            for variant_attribute in variant.variant_attributes.all():
                if attributes.get(variant_attribute.attribute.name):
                    if not variant_attribute.value.value in attributes[variant_attribute.attribute.name]:
                        attributes[variant_attribute.attribute.name].append(variant_attribute.value.value)
                else:
                    attributes[variant_attribute.attribute.name] = [variant_attribute.value.value]
        context["attributes"] = attributes
        reviews = product.reviews.all().prefetch_related("parent_review")
        context["reviews"] = reviews
        return context

class AddReviewView(View):
    def post(self, request, slug, *args, **kwargs):
        product = get_object_or_404(models.Product, slug=slug)
        review_id = request.POST.get("review_id")
        if review_id:
            review = models.Review.objects.get(id=review_id)
        else:
            review = None
        body = request.POST.get("body")
        user = request.user
        if body:
            models.Review.objects.create(product=product, user=user, body=body, parent_review=review)
            return redirect("products:product_detail", slug=slug)
        else:
            return redirect("products:product_detail", slug=slug)

