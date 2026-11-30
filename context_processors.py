from products import  models
from accounts.models import WishListItem
def context_processor(request):
    main_categories = models.Category.objects.filter(
        parent=None,
        is_active=True,
    ).prefetch_related("children").order_by("name")
    user_wish_list_products = models.Product.objects.filter(wish_list_items__user=request.user)
    return {"main_categories": main_categories, "user_wish_list_products": user_wish_list_products}