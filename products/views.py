from django.http.response import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from . import models
from django.views.generic import DetailView
from django.views import View
# Create your views here.
class ProductDetailView(DetailView):
    model = models.Product

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        product = self.object

        attributes = {}

        variants = product.variants.prefetch_related(
            "variant_attributes__attribute",
            "variant_attributes__value"
        )

        for variant in variants:

            for variant_attribute in variant.variant_attributes.all():

                attribute = variant_attribute.attribute
                value = variant_attribute.value

                if attribute.id not in attributes:
                    attributes[attribute.id] = {
                        "name": attribute.name,
                        "values": []
                    }

                if not any(
                    item["id"] == value.id
                    for item in attributes[attribute.id]["values"]
                ):
                    attributes[attribute.id]["values"].append({
                        "id": value.id,
                        "value": value.value
                    })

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
def variant_detail(request, slug):
    if request.method == "GET":
        product = get_object_or_404(
            models.Product,
            slug=slug
        )

        attributes = product.attributes.all()

        selected_attributes = {}

        for attribute in attributes:

            value_id = request.GET.get(
                f"attribute_{attribute.id}"
            )

            if not value_id or not value_id.isdigit():
                return JsonResponse({"available": False})

            value_exists = models.AttributeValue.objects.filter(
                pk=value_id,
                attribute=attribute
            ).exists()

            if not value_exists:
                return JsonResponse({
                    "available": False
                })

            selected_attributes[attribute.id] = int(value_id)

        # دریافت واریانت های محصول
        variants = models.ProductVariant.objects.filter(
            product=product
        ).prefetch_related("variant_attributes")

        for variant in variants:
            variant_attributes = {
                item.attribute_id: item.value_id
                for item in variant.variant_attributes.all()
            }

            if variant_attributes == selected_attributes:
                return JsonResponse({
                    "available": True,
                    "stock": variant.stock,
                    "price": variant.price,
                    "variant_id": variant.id
                })
        return JsonResponse({
            "available": False
        })
    else:
        return redirect("products:product_detail", slug=slug)


