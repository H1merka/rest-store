from django.urls import path
from .views import CartView, CartItemView

app_name = "cart"

urlpatterns = [
    path("", CartView.as_view(), name="detail"),
    path("items/", CartItemView.as_view(), name="item-add"),
    path("items/<int:pk>/", CartItemView.as_view(), name="item-detail"),
]
