from django.db import models
from django.template.defaultfilters import slugify 
from django.core.exceptions import ValidationError
from accounts.models import User
# Create your models here.

class Brand(models.Model):
    name = models.CharField(max_length=30)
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


class Product(models.Model):
    name = models.CharField(max_length=30)
    description = models.TextField()
    short_description = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    slug = models.SlugField(blank=True, unique=True)
    is_active = models.BooleanField(default=True)
    attributes = models.ManyToManyField(Attribute, blank=True)
    brand = models.ForeignKey(Brand, related_name="products", on_delete=models.SET_NULL, blank=True, null=True)
    def save(self, *args, **kwargs):
        self.slug = slugify(self.name)
        super().save(*args, **kwargs)
    def __str__(self):
        return self.name
class AttributeValue(models.Model):
    attribute = models.ForeignKey(Attribute, on_delete=models.CASCADE, related_name="values")
    value = models.CharField(max_length=50)

    def __str__(self):
        return f"{self.attribute.name}: {self.value}"
    
class ProductVariant(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    stock = models.PositiveIntegerField()
    price = models.PositiveIntegerField()

    def __str__(self):
        if not self.pk:
            return "Unsaved Product Variant"

        attributes = ", ".join(
            str(item.value)
            for item in self.variant_attributes.select_related("value")
        )

        return f"{self.product.name} - {attributes or 'Default'}"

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
    body = models.TextField(null=True, blank=True)
    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.product.name} - {self.user} - {self.parent_review}"