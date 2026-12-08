from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from products.models import Product
from rest_framework.exceptions import ValidationError

from cart.models import Cart, CartProduct
from cart.services import add_to_cart, get_or_create_cart, update_cart_item

User = get_user_model()


class CartServicesTestBase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="buyer",
            email="buyer@example.com",
            password="pass12345",
        )
        self.other_user = User.objects.create_user(
            username="other",
            email="other@example.com",
            password="pass12345",
        )
        self.product = Product.objects.create(
            name="Ноутбук",
            description="Хороший",
            price=Decimal("50000.00"),
            stock=10,
            is_active=True,
        )


class GetOrCreateCartTests(CartServicesTestBase):
    def test_creates_cart_when_not_exists(self):
        self.assertFalse(Cart.objects.filter(user=self.user).exists())
        cart = get_or_create_cart(self.user)
        self.assertEqual(cart.user, self.user)
        self.assertTrue(Cart.objects.filter(user=self.user).exists())

    def test_returns_existing_cart(self):
        first = get_or_create_cart(self.user)
        second = get_or_create_cart(self.user)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(Cart.objects.filter(user=self.user).count(), 1)


class AddToCartTests(CartServicesTestBase):
    def test_add_new_product(self):
        item = add_to_cart(self.user, self.product, 2)
        self.assertEqual(item.product, self.product)
        self.assertEqual(item.quantity, 2)
        self.assertEqual(item.cart.user, self.user)

    def test_add_same_product_increments_quantity(self):
        add_to_cart(self.user, self.product, 2)
        item = add_to_cart(self.user, self.product, 3)
        self.assertEqual(item.quantity, 5)
        self.assertEqual(
            CartProduct.objects.filter(
                cart__user=self.user,
                product=self.product,
            ).count(),
            1,
        )

    def test_reject_quantity_below_one(self):
        with self.assertRaises(ValidationError):
            add_to_cart(self.user, self.product, 0)

    def test_reject_negative_quantity(self):
        with self.assertRaises(ValidationError):
            add_to_cart(self.user, self.product, -1)

    def test_reject_quantity_above_stock(self):
        with self.assertRaises(ValidationError):
            add_to_cart(self.user, self.product, 11)

    def test_reject_when_sum_exceeds_stock(self):
        add_to_cart(self.user, self.product, 8)
        with self.assertRaises(ValidationError):
            add_to_cart(self.user, self.product, 5)

    def test_product_isolation_between_users(self):
        add_to_cart(self.user, self.product, 2)
        add_to_cart(self.other_user, self.product, 3)

        first = CartProduct.objects.get(cart__user=self.user).quantity
        second = CartProduct.objects.get(cart__user=self.other_user).quantity
        self.assertEqual(first, 2)
        self.assertEqual(second, 3)


class UpdateCartItemTests(CartServicesTestBase):
    def setUp(self):
        super().setUp()
        self.item = add_to_cart(self.user, self.product, 2)

    def test_update_quantity_success(self):
        item = update_cart_item(self.item, 7)
        self.assertEqual(item.quantity, 7)

    def test_update_to_one(self):
        item = update_cart_item(self.item, 1)
        self.assertEqual(item.quantity, 1)

    def test_update_to_zero_rejected(self):
        with self.assertRaises(ValidationError):
            update_cart_item(self.item, 0)

    def test_update_above_stock_rejected(self):
        with self.assertRaises(ValidationError):
            update_cart_item(self.item, 11)

    def test_update_to_stock_max_allowed(self):
        item = update_cart_item(self.item, 10)
        self.assertEqual(item.quantity, 10)
