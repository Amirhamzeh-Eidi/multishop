import secrets

from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import F, Min, Q
from django.template.defaultfilters import slugify
from django.core.exceptions import ValidationError
from django.urls import reverse

from accounts.models import User
# Create your models here.

class Brand(models.Model):
    name = models.CharField(max_length=30, unique=True)
    slug = models.SlugField(blank=True, unique=True)
    image = models.ImageField(upload_to="products/img/brands")

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.slug = slugify(self.name)
        super().save(*args, **kwargs)
class Attribute(models.Model):
    name = models.CharField(max_length=30)

    def __str__(self):
        return self.name

class Category(models.Model):
    name = models.CharField(max_length=30)
    parent = models.ForeignKey("Category", on_delete=models.PROTECT, related_name="children", null=True, blank=True)
    is_active = models.BooleanField(default=True)
    slug = models.SlugField(blank=True)
    def __str__(self):
        return self.name
    @property
    def active_children(self):
        return self.children.filter(is_active=True)

    def all_children(self):
        all_children = []

        for child in self.children.filter(is_active=True):
            all_children.append(child)
            all_children.extend(child.all_children())

        return all_children
    def clean(self) -> None:
        super().clean()
        if self.parent and self.pk and self.parent.pk == self.pk:
            raise ValidationError(
                "Category cannot be its own parent.",
                code="self_parent"
            )
        if self.parent and not self.parent.is_active:
            raise ValidationError(
                "Category cannot be a child of an inactive category.",
                code="inactive_parent"
            )


        same_name_exists = Category.objects.filter(
            name=self.name,
            parent=self.parent
        ).exclude(pk=self.pk).exists()

        if same_name_exists:
            raise ValidationError(
                "A category with this name already exists under this parent.",
                code="same_name"
            )

        parent = self.parent
        parent_count = 0
        while parent is not None:
            if parent.id and parent.id == self.id:
                raise ValidationError("Circular relationship detected.", code="circular_relationship")
            parent = parent.parent
            parent_count += 1
            if parent_count >2:
                raise ValidationError("this parent cant hold children")


    def save(self, *args, **kwargs):
        self.slug = slugify(self.name)
        self.full_clean()
        super().save(*args, **kwargs)

    def get_category_path(self):
        path = [self]
        parent = self.parent
        while parent is not None:
            path.append(
                parent
            )
            parent = parent.parent
        return path[::-1]

    def get_absolute_url(self):
        return reverse("products:category_product_list", kwargs={"category_slug": self.slug, "category_id": self.id})

class Product(models.Model):
    name = models.CharField(max_length=30)
    description = models.TextField()
    short_description = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    slug = models.SlugField(blank=True)
    is_active = models.BooleanField(default=True)
    attributes = models.ManyToManyField(Attribute, blank=True)
    brand = models.ForeignKey(Brand, related_name="products", on_delete=models.SET_NULL, blank=True, null=True)
    category = models.ForeignKey(Category, blank=True, null=True, on_delete=models.SET_NULL, related_name="products")
    def save(self, *args, **kwargs):
        self.slug = slugify(self.name)
        super().save(*args, **kwargs)
    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("products:product_detail", kwargs={"slug": self.slug, 'pk':self.pk})

class AttributeValue(models.Model):
    attribute = models.ForeignKey(Attribute, on_delete=models.CASCADE, related_name="values")
    value = models.CharField(max_length=50)

    def __str__(self):
        return f"{self.attribute.name}: {self.value}"
    
class ProductVariant(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    stock = models.PositiveIntegerField()
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2)
    compare_at_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        blank=True,
        null=True,
    )
    sku = models.CharField(max_length=50, null=True, blank=True, unique=True)
    def decrease_stock(self, quantity):

        if quantity < 1:
            raise ValidationError("Quantity must be at least 1.")
        updated = ProductVariant.objects.filter(pk=self.pk, stock__gte=quantity).update(stock=F("stock") - quantity)
        if not updated:
            raise ValidationError("Not enough stock.")
        self.refresh_from_db(fields=["stock"])
        return True

    def save(self, *args, **kwargs):
        base = (self.product.slug or "prd").upper()[:8]
        if not self.sku:
            self.sku = f"{base}-{secrets.token_hex(3).upper()}"
        self.full_clean()
        super().save(*args, **kwargs)
    def clean(self) -> None:
        super().clean()
        if self.compare_at_price and self.compare_at_price <= self.price:
            raise ValidationError("compare_at_price must be higher than price", code="compare_at_price")

    def __str__(self):
        if not self.pk:
            return "Unsaved Product Variant"

        attributes = ", ".join(
            str(item.value)
            for item in self.variant_attributes.select_related("value")
        )

        return f"{self.product.name} - {attributes or 'Default'} stock: {self.stock}"

class ProductVariantAttribute(models.Model):
    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.CASCADE,
        related_name="variant_attributes",
    )

    attribute = models.ForeignKey(
        Attribute,
        on_delete=models.PROTECT,
        related_name="variant_attributes",
    )

    value = models.ForeignKey(AttributeValue, on_delete=models.PROTECT, related_name="variant_attributes")

    def clean(self):
        super().clean()

        if not self.variant_id or not self.attribute_id:
            return

        product = self.variant.product

        if not product.attributes.filter(pk=self.attribute_id).exists():
            raise ValidationError({
                "attribute": "this attribute does not exist for this product",
            })
        if self.value.attribute != self.attribute:
            raise ValidationError({"value": "this value does not match for this attribute"})
    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.attribute.name}: {self.value}"

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["variant", "attribute"],
                name="unique_variant_attribute",
            )
        ]
class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="product/img/products")
    is_main = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self):
        return f"{self.product.name} - {'Main' if self.is_main else 'image'}"
    
    def save(self, *args, **kwargs):
        if self.is_main:
            ProductImage.objects.filter(is_main=True, product=self.product).exclude(pk=self.pk).update(is_main=False)
        super().save(*args, **kwargs)

    class Meta:
        ordering = ["-is_main", "created_at"]
        constraints = [
            models.UniqueConstraint(fields=["product"], condition=models.Q(is_main=True), name="unique_main_image_per_product")
        ]
        
class ProductInformation(models.Model):
    name = models.CharField(max_length=30)

    def __str__(self):
        return self.name

class ProductInformationValue(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="information")
    information = models.ForeignKey(ProductInformation, on_delete=models.CASCADE, related_name="values")
    value = models.CharField(max_length=30)
    
    def __str__(self):
        return f"{self.information.name}: {self.value}"
    
    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["product", "information"], 
                name="unique_product_information"
            )
        ]

class Review(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reviews")
    parent_review = models.ForeignKey("Review", on_delete=models.CASCADE, related_name="reviews", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    body = models.TextField()
    rate = models.PositiveIntegerField(choices=[
        (1, "1 star"), (2, "2 star"), (3, "3 star"), (4, "4 star"), (5, "5 star")
    ], default=5, validators=[MaxValueValidator(5), MinValueValidator(1)], blank=True, null=True)
    class Meta:
        ordering = ["-created_at"]
        models.CheckConstraint(
            condition=Q(rate__isnull=True) | (Q(rate__gte=1) & Q(rate__lte=5)),
            name="review_rate_between_1_and_5_or_null",
        )
    def __str__(self):
        return f"{self.product.name} - {self.user} - {self.body}"

    def clean(self):
        super().clean()

        if self.parent_review:
            if self.parent_review.parent_review is not None:
                raise ValidationError({
                    "parent_review": "You can't reply on a reply."
                })
            if self.id and self.parent_review.id == self.id:
                raise ValidationError({"parent_review": "review cant be it's own parent"})

        if self.parent_review is None and self.rate is None:
            raise ValidationError({
                "rate": "A review must have a rating."
            })

        if self.parent_review is not None and self.rate is not None:
            raise ValidationError({
                "rate": "Replies cannot be rated."
            })
    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)