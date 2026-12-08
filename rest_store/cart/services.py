from django.db import transaction
from rest_framework.exceptions import ValidationError

from products.models import Product
from .models import Cart, CartProduct


def get_or_create_cart(user) -> Cart:
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


def add_to_cart(user, product: Product, quantity: int) -> CartProduct:
    if quantity < 1:
        raise ValidationError({"quantity": "Количество должно быть ≥ 1."})
    if quantity > product.stock:
        raise ValidationError({"quantity": "Недостаточно товара на складе."})

    with transaction.atomic():
        cart = get_or_create_cart(user)
        item, created = CartProduct.objects.get_or_create(
            cart=cart, product=product,
            defaults={"quantity": quantity},
        )
        if not created:
            new_qty = item.quantity + quantity
            if new_qty > product.stock:
                raise ValidationError(
                    {"quantity": "Суммарное количество превышает остаток."}
                )
            item.quantity = new_qty
            item.save(update_fields=["quantity"])
    return item


def update_cart_item(item: CartProduct, quantity) -> CartProduct:
    if not isinstance(quantity, int) or quantity < 1:
        raise ValidationError({"quantity": "Должно быть ≥ 1."})
    if quantity > item.product.stock:
        raise ValidationError(
            {"quantity": f"На складе только {item.product.stock}."}
        )
    item.quantity = quantity
    item.save(update_fields=["quantity"])
    return item
