from products import  models
def context_processor(request):
    main_categories = models.Category.objects.filter(
        parent=None,
        is_active=True,
    ).prefetch_related("children").order_by("name")
    return {"main_categories": main_categories}