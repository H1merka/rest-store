from rest_framework import status, viewsets
from rest_framework.response import Response

from .serializers import CartItemSerializer, CartSerializer
from .services import add_to_cart, get_or_create_cart
from .models import CartProduct


class CartView(viewsets.GenericViewSet):
    serializer_class = CartSerializer

    def list(self, request):
        cart = get_or_create_cart(request.user)
        return Response(CartSerializer(cart).data)


class CartItemViewSet(viewsets.ModelViewSet):
    serializer_class = CartItemSerializer
    http_method_names = ["get", "post", "patch", "delete"]

    def get_queryset(self):
        return (CartProduct.objects
                .filter(cart__user=self.request.user)
                .select_related("product"))

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = add_to_cart(
            request.user,
            serializer.validated_data["product"],
            serializer.validated_data["quantity"],
        )
        return Response(
            CartItemSerializer(item).data,
            status=status.HTTP_201_CREATED,
        )