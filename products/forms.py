from django.core.exceptions import ValidationError
from django.forms.models import BaseInlineFormSet
from . import models


class ProductVariantAttributeFormSet(BaseInlineFormSet):

    def clean(self):
        super().clean()

        attributes = set()
        current_combination = set()
        product = self.instance.product

        for form in self.forms:

            if not form.cleaned_data:
                continue

            if form.cleaned_data.get("DELETE"):
                continue

            attribute = form.cleaned_data.get("attribute")
            value = form.cleaned_data.get("value")

            if not attribute or not value:
                continue

            if attribute.pk in attributes:
                form.add_error(
                    "attribute",
                    "A variant cannot have more than one value for the same attribute."
                )
            else:
                attributes.add(attribute.pk)

            if not product.attributes.filter(pk=attribute.pk).exists():
                form.add_error(
                    "attribute",
                    "This attribute does not belong to this product."
                )

            if value.attribute_id != attribute.pk:
                form.add_error(
                    "value",
                    "This value does not belong to this attribute."
                )

            current_combination.add((attribute.pk, value.pk))

        product_attributes = set(
            product.attributes.values_list("id", flat=True)
        )

        if attributes != product_attributes:
            missing_attributes = product_attributes - attributes

            missing_names = models.Attribute.objects.filter(
                id__in=missing_attributes
            ).values_list("name", flat=True)

            raise ValidationError(
                f"Variant must contain all product attributes. "
                f"Missing: {list(missing_names)}",
                code="invalid"
            )

        existing_variants = models.ProductVariant.objects.filter(
            product=product
        ).exclude(pk=self.instance.pk)

        for variant in existing_variants:

            existing_combination = set(
                variant.variant_attributes.values_list(
                    "attribute_id",
                    "value_id"
                )
            )

            if current_combination == existing_combination:
                raise ValidationError(
                    "A variant with this exact combination already exists.",
                    code="duplicate"
                )