from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import CartItemViewSet, CartView

app_name = "cart"

router = DefaultRouter()
router.register("items", CartItemViewSet, basename="cart-item")

urlpatterns = [
    path("", CartView.as_view(), name="detail"),
    path("", include(router.urls)),
]
