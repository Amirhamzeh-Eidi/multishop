from decimal import Decimal, InvalidOperation
from multiprocessing import context

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Prefetch, Exists, OuterRef, query, Q, Avg, Count
from django.db.models import Min, Max
from django.http.response import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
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
            obj = get_object_or_404(models.Product, id=pk, is_active=True)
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
        rating_stats = reviews.aggregate(
            avg_rate=Avg('rate'),
            rate_count=Count('id'),
            five_stars=Count('id', filter=Q(rate=5)),
            four_stars=Count('id', filter=Q(rate=4)),
            three_stars=Count('id', filter=Q(rate=3)),
            two_stars=Count('id', filter=Q(rate=2)),
            one_star=Count('id', filter=Q(rate=1)),
        )
        # rating = models.Review.objects.filter(product=self.object, parent_review=None).aggregate(avg_rate=Avg("rate"), rate_count=Count("rate"))
        context["rating"] = rating_stats
        return context

class AddReviewView(LoginRequiredMixin, View):
    def redirect_to_reviews(self, product):
        url = reverse(
            "products:product_detail",
            kwargs={"slug": product.slug, "pk": product.id},
        )
        return redirect(url + "#tab-pane-3")

    def post(self, request, *args, **kwargs):
        pk = self.kwargs.get("pk")
        slug = self.kwargs.get("slug")
        product = get_object_or_404(models.Product, id=pk)
        review_id = request.POST.get("review_id")
        if product and slug:
            if product.slug != slug:
                return redirect("products:add_review", slug=product.slug, pk=pk)
        if review_id:
            parent_review = get_object_or_404(
                models.Review,
                id=review_id,
                product=product,
                parent_review__isnull=True,
            )
            rate = None
        else:
            parent_review = None
            raw_rate = request.POST.get("rate")
            try:
                rate = int(raw_rate) if raw_rate else None
            except (TypeError, ValueError):
                rate = None

        body = request.POST.get("body")
        user = request.user
        if body:
            if parent_review is None and rate not in (1, 2, 3, 4, 5):
                messages.error(
                    request,
                    "Please select a rating before submitting your review.",
                )
                return self.redirect_to_reviews(product)

            models.Review.objects.create(
                product=product,
                user=user,
                body=body,
                parent_review=parent_review,
                rate=rate,
            )
            return self.redirect_to_reviews(product)
        else:
            return self.redirect_to_reviews(product)
def variant_detail(request, slug):
    if request.method == "GET":
        product = get_object_or_404(
            models.Product,
            slug=slug,
            is_active=True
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
    queryset = models.Product.objects.all().filter(is_active=True).prefetch_related(Prefetch('variants', queryset=models.ProductVariant.objects.order_by("price").all()))
    context_object_name = "products"
    paginate_by = 10


    def get_queryset(self):
        queryset = super().get_queryset()
        q = self.request.GET.get("q")
        if q:
            queryset = queryset.filter(Q(name__icontains=q)|Q(brand__name__icontains=q)|Q(category__name__icontains=q)|Q(description__icontains=q))
        try:
            min_price = Decimal(self.request.GET["min_price"]) if self.request.GET.get("min_price") else None
            max_price = Decimal(self.request.GET["max_price"]) if self.request.GET.get("max_price") else None
        except (InvalidOperation, ValueError):
            min_price = max_price = None
        sort_options = {
            "newest": "-created_at",
            "oldest": "created_at",
            "price_asc": "min_price",
            "price_desc": "-min_price",
        }

        queryset = queryset.annotate(
            min_price=Min("variants__price"),
            max_price=Max("variants__price"),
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
        if min_price is not None and max_price is not None and min_price > max_price:
            min_price, max_price = max_price, min_price
        price_filters = {}

        if min_price is not None:
            price_filters["variants__price__gte"] = min_price

        if max_price is not None:
            price_filters["variants__price__lte"] = max_price

        if price_filters:
            queryset = queryset.filter(**price_filters).distinct()
        category_slug = self.kwargs.get("category_slug")
        category_id = self.kwargs.get("category_id")
        if category_slug and category_id:
            queryset = services.get_category_products(queryset=queryset, category=get_object_or_404(models.Category, pk=category_id))
        selected_brands = [
            value
            for key, values in self.request.GET.lists()
            if key.startswith("brand_")
            for value in values
            if value.isdigit()
        ]
        self.available_brands = models.Brand.objects.filter(
            products__in=queryset
        ).distinct()

        if selected_brands:
            queryset = queryset.filter(
                brand_id__in=selected_brands
            ).distinct()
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
        queryset = self.object_list
        prices = models.Product.objects.aggregate(
            min_price=Min('variants__price'),
            max_price=Max('variants__price')
        )
        context['min_price'] = prices["min_price"] or 0
        context['max_price'] = prices["max_price"] or 0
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
        context["brands"] = getattr(
            self, "available_brands", models.Brand.objects.none()
        )
        return context



class CategoryListView(ListView):
    model = models.Category
    template_name = "products/category_list.html"
    context_object_name = "categories"

    def get_queryset(self):
        return models.Category.objects.filter(
            parent__isnull=True,
            is_active=True,
        ).order_by("name")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        categories = list(
            models.Category.objects.filter(is_active=True).order_by("name")
        )
        categories_by_id = {category.id: category for category in categories}
        direct_counts = dict(
            models.Product.objects.filter(
                is_active=True,
                category__isnull=False,
            )
            .values("category_id")
            .annotate(total=Count("id"))
            .values_list("category_id", "total")
        )

        for category in categories:
            category.child_categories = []
            category.direct_product_count = direct_counts.get(category.id, 0)
            category.product_count = category.direct_product_count

        for category in categories:
            parent = categories_by_id.get(category.parent_id)
            if parent is not None:
                parent.child_categories.append(category)

        def count_products(category):
            category.product_count = category.direct_product_count + sum(
                count_products(child) for child in category.child_categories
            )
            return category.product_count

        root_categories = [
            category for category in categories if category.parent_id is None
        ]
        for category in root_categories:
            count_products(category)

        context["categories"] = root_categories
        context["total_product_count"] = models.Product.objects.filter(
            is_active=True
        ).count()
        context["total_category_count"] = len(categories)
        return context


@require_GET
def product_quick_view(request, pk, slug):
    product = get_object_or_404(
        models.Product.objects.filter(is_active=True).select_related(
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

class BrandProductListView(ProductListView):
    template_name = "products/brand_detail.html"

    def get_queryset(self):
        self.brand = get_object_or_404(
            models.Brand, slug=self.kwargs.get("slug")
        )
        return super().get_queryset().filter(brand=self.brand)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["brand"] = self.brand
        return context


class CompareProductsView(ListView):
    model = models.Product
    template_name = "products/compare.html"
    def get_queryset(self):
        compare_list = self.request.session.get("compare_list")
        if compare_list:
            queryset = models.Product.objects.filter(id__in=compare_list, is_active=True).select_related("brand", "category").prefetch_related(Prefetch("variants", queryset=models.ProductVariant.objects.order_by("price").prefetch_related("variant_attributes__attribute", "variant_attributes__value")))
        else:
            queryset = None
        return queryset

class CompareManagerView(View):
    def post(self, request, *args, **kwargs):
        product_id = request.POST.get("product_id")
        product = get_object_or_404(models.Product, pk=product_id, is_active=True)
        compare_list = self.request.session.get("compare_list", [])
        if product.id in compare_list:
            compare_list.remove(product.id)
        elif product.id not in compare_list:
            compare_list.append(product.id)
        self.request.session["compare_list"] = compare_list
        return redirect(request.META.get('HTTP_REFERER', '/'))


class CategoryDetailView(DetailView):
    model = models.Category
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        categories = models.Category.objects.all()
        total_category_count = categories.count()
        total_product_count = models.Product.objects.filter(is_active=True).count()
        context["total_category_count"] = total_category_count
        context["total_product_count"] = total_product_count
        context["categories"] = categories
        return context

