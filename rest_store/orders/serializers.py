from rest_framework import serializers

from .models import Order, OrderProduct


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderProduct
        fields = ("id", "product", "product_name", "price", "quantity")


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = ("id", "status", "total", "created_at", "items")
        read_only_fields = ("id", "status", "total", "created_at", "items")
