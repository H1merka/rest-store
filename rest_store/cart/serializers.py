from rest_framework import serializers

from .models import Cart, CartProduct


class CartItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    price = serializers.DecimalField(
        source="product.price",
        max_digits=10,
        decimal_places=2,
        read_only=True,
    )

    class Meta:
        model = CartProduct
        fields = ("id", "product", "product_name", "price", "quantity")


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    total = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = ("id", "items", "total")

    def get_total(self, obj) -> str:
        return str(
            sum(
                (i.product.price * i.quantity for i in obj.items.all()),
                start=0,
            )
        )
