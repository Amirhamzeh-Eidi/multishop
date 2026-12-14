from django.urls import path
from . import views
app_name = "products"

urlpatterns = [
    path("detail/<int:pk>/<slug:slug>/", views.ProductDetailView.as_view(), name="product_detail"),
    path("add-review/<int:pk>/<slug:slug>/", views.AddReviewView.as_view(), name="add_review"),
    path("variant/<slug:slug>/", views.variant_detail, name="variant_detail"),
    path("categories/", views.CategoryListView.as_view(), name="category_list"),
    path("", views.ProductListView.as_view(), name="product_list"),
    path("<int:category_id>/<slug:category_slug>/", views.ProductListView.as_view(), name="category_product_list"),
    path("brand/<slug:slug>/", views.BrandProductListView.as_view(), name="brand_product_list"),
    path(
        "<int:pk>/<slug:slug>/quick-view/",
        views.product_quick_view,
        name="product_quick_view",
    ),
    path("compare-products/", views.CompareProductsView.as_view(), name="compare_products"),
    path("compare-managers/", views.CompareManagerView.as_view(), name="compare_managers"),
]
