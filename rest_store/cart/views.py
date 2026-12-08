from rest_framework import viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import CartProduct
from .serializers import CartItemSerializer, CartSerializer
from .services import add_to_cart, get_or_create_cart, update_cart_item


class CartView(APIView):
    """GET /api/v1/cart/ — текущая корзина + сумма."""

    def get(self, request):
        cart = get_or_create_cart(request.user)
        return Response(CartSerializer(cart).data)


class CartItemViewSet(viewsets.ModelViewSet):
    serializer_class = CartItemSerializer
    http_method_names = ["get", "post", "patch", "delete"]

    def get_queryset(self):
        return CartProduct.objects.filter(cart__user=self.request.user).select_related(
            "product"
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = add_to_cart(
            request.user,
            serializer.validated_data["product"],
            serializer.validated_data["quantity"],
        )
        headers = self.get_success_headers(serializer.data)
        return Response(
            CartItemSerializer(item).data,
            status=201,
            headers=headers,
        )

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        quantity = serializer.validated_data.get("quantity", instance.quantity)
        instance = update_cart_item(instance, quantity)
        return Response(CartItemSerializer(instance).data)
