from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from products.models import Product


class ProductModelTests(TestCase):
    def test_str_returns_name(self):
        product = Product.objects.create(
            name="Ноутбук",
            description="Хороший",
            price=Decimal("50000.00"),
            stock=10,
        )
        self.assertEqual(str(product), "Ноутбук")

    def test_default_is_active_true(self):
        product = Product.objects.create(
            name="Мышь",
            description="—",
            price=Decimal("1000.00"),
            stock=5,
        )
        self.assertTrue(product.is_active)

    def test_default_stock_zero(self):
        product = Product.objects.create(
            name="Клавиатура",
            description="—",
            price=Decimal("3000.00"),
        )
        self.assertEqual(product.stock, 0)

    def test_created_at_auto_set(self):
        product = Product.objects.create(
            name="Монитор",
            description="—",
            price=Decimal("20000.00"),
            stock=3,
        )
        self.assertIsNotNone(product.created_at)

    def test_price_negative_fails_validation(self):
        product = Product(
            name="Брак",
            description="—",
            price=Decimal("-1.00"),
            stock=1,
        )
        with self.assertRaises(ValidationError):
            product.full_clean()
