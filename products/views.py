from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Prefetch, Exists, OuterRef, query
from django.db.models import Min, Max
from django.http.response import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET

from . import models, services
from django.views.generic import DetailView, ListView, TemplateView
from django.views import View
# Create your views here.
class ProductDetailView(DetailView):
    model = models.Product
    def get_object(self, queryset=None):
        obj = super().get_object()
        slug = self.kwargs.get("slug")
        pk = self.kwargs.get("pk")
        if slug and pk:
            obj = get_object_or_404(models.Product, id=pk)
        return obj
    def get(self, request, *args, **kwargs):
        self.object = self.get_object()
        if self.object.slug != self.kwargs.get("slug"):
            return redirect("products:product_detail", slug=self.object.slug, pk=self.object.id)
        return super().get(request, *args, **kwargs)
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

        reviews = product.reviews.filter(
            parent_review__isnull=True
        ).order_by("-created_at").prefetch_related(
            Prefetch(
                "reviews",
                queryset=models.Review.objects.order_by("created_at")
            )
        )
        context["reviews"] = reviews
        return context

class AddReviewView(LoginRequiredMixin, View):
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

class ProductListView(ListView):
    queryset = models.Product.objects.all().prefetch_related(Prefetch('variants', queryset=models.ProductVariant.objects.order_by("price").all()))
    context_object_name = "products"
    paginate_by = 10


    def get_queryset(self):
        queryset = super().get_queryset()
        q = self.request.GET.get("q")
        if q:
            return queryset.filter(name__icontains=q)
        min_price = self.request.GET.get("min_price")
        max_price = self.request.GET.get("max_price")
        prices = queryset.aggregate(
            min_price=Min('variants__price'),
            max_price=Max('variants__price')
        )
        sort_options = {
            "newest": "-created_at",
            "oldest": "created_at",
            "price_asc": "min_price",
            "price_desc": "-min_price",
        }

        queryset = queryset.annotate(
            min_price=Min("variants__price"),
        )

        sort_by = self.request.GET.get("sort_by", "newest")

        ordering = sort_options.get(sort_by, "-created_at")
        queryset = queryset.order_by(ordering, "-id")
        if self.request.GET.get("in_stock") == 'True':
            queryset = queryset.filter(variants__isnull=False, variants__stock__gt=0).distinct()
        available_variants = models.ProductVariant.objects.filter(
            product_id=OuterRef('pk'),
            stock__gt=0
        )

        queryset = queryset.annotate(
            has_stock=Exists(available_variants)
        )
        attributes = models.Attribute.objects.filter(
            product__in=queryset
        ).distinct()
        values = []
        for attribute in attributes:
            value = self.request.GET.getlist(f"attribute_{attribute.id}")
            if value:
                values.extend(value)
        if values:
            queryset = queryset.filter(variants__variant_attributes__value__in=values).distinct()
        if min_price and int(min_price) <= prices['max_price'] and max_price and int(max_price) >= prices['min_price']:
            queryset = queryset.filter(variants__price__range=(int(min_price), int(max_price))).distinct()
        category_slug = self.kwargs.get("category_slug")
        category_id = self.kwargs.get("category_id")
        if category_slug and category_id:
            queryset = services.get_category_products(queryset=queryset, category=get_object_or_404(models.Category, pk=category_id))
        return queryset
    def get(self, request, *args, **kwargs):
        category_slug = self.kwargs.get("category_slug")
        category_id = self.kwargs.get("category_id")
        if category_slug and category_id:
            category = get_object_or_404(models.Category, pk=category_id)
            if category_slug != category.slug:
                return redirect("products:category_product_list", category_slug=category.slug, category_id=category.id)
        return super().get(request, *args, **kwargs)
    def get_paginate_by(self, queryset):
        allowed_numbers = [10, 20, 30, 50]
        try:
            number = int(self.request.GET.get("number_per_page", 10))
        except (ValueError, TypeError):
            number = 10
        return number if number in allowed_numbers else 10

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        queryset = self.get_queryset()
        prices = queryset.aggregate(
            min_price=Min('variants__price'),
            max_price=Max('variants__price')
        )
        context['min_price'] = prices["min_price"]
        context['max_price'] = prices["max_price"]
        attributes = models.Attribute.objects.filter(
            product__in=queryset
        ).distinct()
        values = models.AttributeValue.objects.filter(
            variant_attributes__attribute__in=attributes,
            variant_attributes__variant__product__in=queryset
        ).distinct()
        attributes_list = []
        for attribute in attributes:
            attributes_list.append({
            'id':str(attribute.id),
            'name':attribute.name,
            "values":[{"id": str(value.id), "name": value.value}for value in values if value.attribute==attribute]
        })
        selected_values = []
        for attribute in attributes_list:
            value = self.request.GET.getlist(f"attribute_{attribute["id"]}")
            if value:
                selected_values.extend(value)
        context["selected_values"] = selected_values
        context['attributes'] = attributes_list
        category_slug = self.kwargs.get("category_slug")
        category_id = self.kwargs.get("category_id")
        if category_slug and category_id:
            context["category"] = models.Category.objects.get(id=category_id)
        return context



@require_GET
def product_quick_view(request, pk, slug):
    product = get_object_or_404(
        models.Product.objects.select_related(
            "brand",
            "category",
        ).prefetch_related(
            "images",
            Prefetch(
                "variants",
                queryset=models.ProductVariant.objects.order_by("price").prefetch_related(
                Prefetch(
                    "variant_attributes",
                    queryset=models.ProductVariantAttribute.objects.select_related(
                        "attribute",
                        "value",
                    ),
                )
            ),
            ),
        ),
        pk=pk,
        slug=slug,
    )

    return render(
        request,
        "products/product_quick_view.html",
        {"product": product},
    )
