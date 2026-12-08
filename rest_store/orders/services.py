from decimal import Decimal

from cart.models import Cart
from django.db import transaction
from products.models import Product
from rest_framework.exceptions import ValidationError
from users.models import BalanceTransaction, User

from .models import Order, OrderProduct
from .notifications import notify_order_created


def checkout(user: User) -> Order:
    with transaction.atomic():
        cart = Cart.objects.filter(user=user).first()
        if not cart:
            raise ValidationError("Корзина пуста.")

        items = list(cart.items.select_related("product"))
        if not items:
            raise ValidationError("Корзина пуста.")

        product_ids = [i.product_id for i in items]
        locked_products = {
            p.pk: p
            for p in Product.objects.select_for_update().filter(pk__in=product_ids)
        }

        total = Decimal(0)
        for item in items:
            product = locked_products[item.product_id]
            if not product.is_active:
                raise ValidationError(f"Товар «{product.name}» недоступен.")
            if product.stock < item.quantity:
                raise ValidationError(
                    f"«{product.name}»: на складе {product.stock}, "
                    f"в корзине {item.quantity}."
                )
            total += product.price * item.quantity

        locked_user = User.objects.select_for_update().get(pk=user.pk)
        if locked_user.balance < total:
            raise ValidationError(
                f"Недостаточно средств: нужно {total}, "
                f"на балансе {locked_user.balance}."
            )

        order = Order.objects.create(
            user=locked_user,
            total=total,
            status=Order.Status.PAID,
        )
        OrderProduct.objects.bulk_create(
            [
                OrderProduct(
                    order=order,
                    product=locked_products[item.product_id],
                    product_name=locked_products[item.product_id].name,
                    price=locked_products[item.product_id].price,
                    quantity=item.quantity,
                )
                for item in items
            ]
        )

        for item in items:
            product = locked_products[item.product_id]
            product.stock -= item.quantity
            product.save(update_fields=["stock"])

        locked_user.balance -= total
        locked_user.save(update_fields=["balance"])
        BalanceTransaction.objects.create(
            user=locked_user,
            amount=-total,
            type=BalanceTransaction.Type.ORDER_PAYMENT,
            order=order,
        )

        cart.items.all().delete()

    notify_order_created(order)
    return order
