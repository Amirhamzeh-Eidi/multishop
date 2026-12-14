from django.contrib.auth.base_user import AbstractBaseUser

from products import  models
from accounts.models import WishListItem
def context_processor(request):
    main_categories = models.Category.objects.filter(
        parent=None,
        is_active=True,
    ).prefetch_related("children").order_by("name")
    user = request.user
    if user.is_authenticated:
        user_wish_list_products = models.Product.objects.filter(wish_list_items__user=request.user, is_active=True)
    else:
        user_wish_list_products = []
    return {
        "main_categories": main_categories,
        "user_wish_list_products": user_wish_list_products,
        "compare_list": request.session.get("compare_list", []),
    }