from django.db import transaction
from django.core.exceptions import ValidationError

from products.models import Category


@transaction.atomic
def delete_category(category):

    if category.products.exists():
        raise ValidationError(
            "This category has products."
        )

    if category.children.exists():
        raise ValidationError(
            "This category has subcategories."
        )

    category.delete()

from django.db import transaction
from django.core.exceptions import ValidationError

@transaction.atomic
def delete_category(category):

    if category.products.exists():
        raise ValidationError(
            "This category has products."
        )

    if category.children.exists():
        raise ValidationError(
            "This category has subcategories."
        )

    category.delete()

def get_category_products(queryset, category):
    children = category.all_children()
    children.append(category)
    return queryset.filter(category__in=children)

