from django.urls import path
from . import views
app_name = 'carts'
urlpatterns = [
    path("add-product/", views.ManageCartItemView.as_view(), name="manage-cart-item"),
    path("", views.CartDetailView.as_view(), name="cart_detail"),
]