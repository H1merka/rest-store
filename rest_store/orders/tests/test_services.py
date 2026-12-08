from decimal import Decimal
from unittest.mock import patch

from cart.models import Cart, CartProduct
from cart.services import add_to_cart
from django.contrib.auth import get_user_model
from django.test import TestCase
from products.models import Product
from rest_framework.exceptions import ValidationError
from users.models import BalanceTransaction

from orders.models import Order, OrderProduct
from orders.services import checkout

User = get_user_model()


class CheckoutTestBase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="buyer",
            email="buyer@example.com",
            password="pass12345",
            balance=Decimal("100000.00"),
        )
        self.product = Product.objects.create(
            name="Ноутбук",
            description="Хороший",
            price=Decimal("50000.00"),
            stock=10,
            is_active=True,
        )
        self.product2 = Product.objects.create(
            name="Мышь",
            description="Простая",
            price=Decimal("1000.00"),
            stock=5,
            is_active=True,
        )
        self.notify_patcher = patch("orders.services.notify_order_created")
        self.notify_mock = self.notify_patcher.start()
        self.addCleanup(self.notify_patcher.stop)


class CheckoutSuccessTests(CheckoutTestBase):
    def setUp(self):
        super().setUp()
        add_to_cart(self.user, self.product, 2)
        from cart.models import CartProduct

        CartProduct.objects.filter(cart__user=self.user).delete()
        add_to_cart(self.user, self.product, 1)
        add_to_cart(self.user, self.product2, 2)

    def test_order_created(self):
        order = checkout(self.user)
        self.assertIsNotNone(order.pk)
        self.assertEqual(order.user, self.user)
        self.assertEqual(order.status, Order.Status.PAID)

    def test_total_calculated_correctly(self):
        order = checkout(self.user)
        self.assertEqual(order.total, Decimal("52000.00"))

    def test_balance_deducted(self):
        checkout(self.user)
        self.user.refresh_from_db()
        self.assertEqual(self.user.balance, Decimal("48000.00"))

    def test_stock_reduced(self):
        checkout(self.user)
        self.product.refresh_from_db()
        self.product2.refresh_from_db()
        self.assertEqual(self.product.stock, 9)
        self.assertEqual(self.product2.stock, 3)

    def test_cart_cleared(self):
        checkout(self.user)
        cart = Cart.objects.get(user=self.user)
        self.assertEqual(cart.items.count(), 0)

    def test_order_items_created_with_snapshots(self):
        order = checkout(self.user)
        items = order.items.all()
        self.assertEqual(items.count(), 2)

        notebook_item = items.get(product=self.product)
        self.assertEqual(notebook_item.product_name, "Ноутбук")
        self.assertEqual(notebook_item.price, Decimal("50000.00"))
        self.assertEqual(notebook_item.quantity, 1)

        mouse_item = items.get(product=self.product2)
        self.assertEqual(mouse_item.product_name, "Мышь")
        self.assertEqual(mouse_item.price, Decimal("1000.00"))
        self.assertEqual(mouse_item.quantity, 2)

    def test_balance_transaction_created(self):
        order = checkout(self.user)
        tx = BalanceTransaction.objects.get(order=order)
        self.assertEqual(tx.user, self.user)
        self.assertEqual(tx.amount, Decimal("-52000.00"))
        self.assertEqual(tx.type, BalanceTransaction.Type.ORDER_PAYMENT)

    def test_notification_sent(self):
        order = checkout(self.user)
        self.notify_mock.assert_called_once()
        self.assertEqual(self.notify_mock.call_args[0][0].pk, order.pk)

    def test_snapshot_survives_product_price_change(self):
        order = checkout(self.user)
        self.product.price = Decimal("99999.00")
        self.product.name = "Ноутбук PRO"
        self.product.save()

        item = order.items.get(product=self.product)
        self.assertEqual(item.price, Decimal("50000.00"))
        self.assertEqual(item.product_name, "Ноутбук")


class CheckoutEmptyCartTests(CheckoutTestBase):
    def test_raise_when_no_cart(self):
        with self.assertRaises(ValidationError):
            checkout(self.user)

    def test_raise_when_cart_exists_but_empty(self):
        Cart.objects.create(user=self.user)
        with self.assertRaises(ValidationError):
            checkout(self.user)

    def test_no_changes_on_empty_cart(self):
        with self.assertRaises(ValidationError):
            checkout(self.user)
        self.user.refresh_from_db()
        self.assertEqual(self.user.balance, Decimal("100000.00"))
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(OrderProduct.objects.count(), 0)


class CheckoutInsufficientBalanceTests(CheckoutTestBase):
    def setUp(self):
        super().setUp()
        self.user.balance = Decimal("1000.00")
        self.user.save()
        add_to_cart(self.user, self.product, 1)

    def test_raise_when_balance_too_low(self):
        with self.assertRaises(ValidationError):
            checkout(self.user)

    def test_rollback_on_insufficient_balance(self):
        with self.assertRaises(ValidationError):
            checkout(self.user)

        self.user.refresh_from_db()
        self.product.refresh_from_db()
        cart = Cart.objects.get(user=self.user)

        self.assertEqual(self.user.balance, Decimal("1000.00"))
        self.assertEqual(self.product.stock, 10)
        self.assertEqual(cart.items.count(), 1)
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(OrderProduct.objects.count(), 0)
        self.assertEqual(BalanceTransaction.objects.count(), 0)
        self.notify_mock.assert_not_called()


class CheckoutInsufficientStockTests(CheckoutTestBase):
    def setUp(self):
        super().setUp()
        self.user.balance = Decimal("1000000.00")
        self.user.save()
        add_to_cart(self.user, self.product, 5)
        self.product.stock = 2
        self.product.save()

    def test_raise_when_stock_too_low(self):
        with self.assertRaises(ValidationError):
            checkout(self.user)

    def test_rollback_on_insufficient_stock(self):
        with self.assertRaises(ValidationError):
            checkout(self.user)

        self.user.refresh_from_db()
        self.product.refresh_from_db()
        cart = Cart.objects.get(user=self.user)

        self.assertEqual(self.user.balance, Decimal("1000000.00"))
        self.assertEqual(self.product.stock, 2)
        self.assertEqual(cart.items.count(), 1)
        self.assertEqual(Order.objects.count(), 0)
        self.notify_mock.assert_not_called()


class CheckoutInactiveProductTests(CheckoutTestBase):
    def setUp(self):
        super().setUp()
        add_to_cart(self.user, self.product, 1)
        self.product.is_active = False
        self.product.save()

    def test_raise_when_product_inactive(self):
        with self.assertRaises(ValidationError):
            checkout(self.user)

    def test_rollback_on_inactive_product(self):
        with self.assertRaises(ValidationError):
            checkout(self.user)

        self.user.refresh_from_db()
        self.product.refresh_from_db()

        self.assertEqual(self.user.balance, Decimal("100000.00"))
        self.assertEqual(self.product.stock, 10)
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(CartProduct.objects.filter(cart__user=self.user).count(), 1)
        self.notify_mock.assert_not_called()


class CheckoutEdgeCasesTests(CheckoutTestBase):
    def test_exact_balance_allowed(self):
        self.user.balance = Decimal("50000.00")
        self.user.save()
        add_to_cart(self.user, self.product, 1)

        order = checkout(self.user)
        self.user.refresh_from_db()
        self.assertEqual(order.total, Decimal("50000.00"))
        self.assertEqual(self.user.balance, Decimal("0.00"))

    def test_exact_stock_allowed(self):
        self.user.balance = Decimal("500000.00")
        self.user.save()
        add_to_cart(self.user, self.product, 10)
        order = checkout(self.user)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 0)
        self.assertEqual(order.items.get().quantity, 10)

    def test_second_checkout_after_success_empty_cart(self):
        add_to_cart(self.user, self.product, 1)
        checkout(self.user)

        with self.assertRaises(ValidationError):
            checkout(self.user)

    def test_checkout_does_not_touch_other_users_cart(self):
        other = User.objects.create_user(
            username="other",
            email="other@example.com",
            password="pass12345",
            balance=Decimal("0.00"),
        )
        add_to_cart(other, self.product, 2)
        add_to_cart(self.user, self.product, 1)

        checkout(self.user)

        other_cart = Cart.objects.get(user=other)
        self.assertEqual(other_cart.items.count(), 1)
        self.assertEqual(other_cart.items.first().quantity, 2)
