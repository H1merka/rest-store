from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from products.models import Product

User = get_user_model()


class ProductApiTestBase(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin",
            email="admin@example.com",
            password="pass12345",
            is_staff=True,
        )
        self.user = User.objects.create_user(
            username="buyer",
            email="buyer@example.com",
            password="pass12345",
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
        self.list_url = reverse("products:product-list")
        self.detail_url = reverse("products:product-detail", args=[self.product.pk])

    def _payload(self, **overrides):
        data = {
            "name": "Клавиатура",
            "description": "Механическая",
            "price": "3500.00",
            "stock": 7,
        }
        data.update(overrides)
        return data


class ProductListApiTests(ProductApiTestBase):
    def test_anonymous_can_list(self):
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

    def test_authenticated_can_list(self):
        self.client.force_authenticate(self.user)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

    def test_admin_can_list(self):
        self.client.force_authenticate(self.admin)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_list_contains_expected_fields(self):
        response = self.client.get(self.list_url)
        item = response.data[0]
        for field in (
            "id",
            "name",
            "description",
            "price",
            "stock",
            "is_active",
            "created_at",
        ):
            self.assertIn(field, item)

    def test_anonymous_can_retrieve(self):
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.product.pk)
        self.assertEqual(Decimal(response.data["price"]), Decimal("50000.00"))

    def test_retrieve_unknown_returns_404(self):
        response = self.client.get(
            reverse("products:product-detail", args=[999999]),
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_search_by_name(self):
        response = self.client.get(self.list_url, {"search": "Ноут"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["name"], "Ноутбук")

    def test_ordering_by_price(self):
        response = self.client.get(self.list_url, {"ordering": "price"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        prices = [Decimal(item["price"]) for item in response.data]
        self.assertEqual(prices, sorted(prices))


class ProductCreateApiTests(ProductApiTestBase):
    def test_anonymous_forbidden(self):
        response = self.client.post(self.list_url, self._payload())
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )
        self.assertEqual(Product.objects.count(), 2)

    def test_regular_user_forbidden(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(self.list_url, self._payload())
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Product.objects.count(), 2)

    def test_admin_can_create(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(self.list_url, self._payload())
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Product.objects.count(), 3)
        self.assertEqual(response.data["name"], "Клавиатура")
        self.assertEqual(Decimal(response.data["price"]), Decimal("3500.00"))

    def test_admin_create_missing_required_field(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(self.list_url, {"name": "Только имя"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("price", response.data)
        self.assertIn("description", response.data)

    def test_admin_create_negative_price_rejected(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            self.list_url,
            self._payload(price="-10.00"),
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_admin_create_negative_stock_rejected(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            self.list_url,
            self._payload(stock=-1),
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class ProductUpdateApiTests(ProductApiTestBase):
    def test_anonymous_forbidden(self):
        response = self.client.patch(self.detail_url, {"price": "1.00"})
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )
        self.product.refresh_from_db()
        self.assertEqual(self.product.price, Decimal("50000.00"))

    def test_regular_user_forbidden(self):
        self.client.force_authenticate(self.user)
        response = self.client.patch(self.detail_url, {"price": "1.00"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.product.refresh_from_db()
        self.assertEqual(self.product.price, Decimal("50000.00"))

    def test_admin_can_patch_price(self):
        self.client.force_authenticate(self.admin)
        response = self.client.patch(self.detail_url, {"price": "55000.00"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.product.refresh_from_db()
        self.assertEqual(self.product.price, Decimal("55000.00"))

    def test_admin_can_patch_stock(self):
        self.client.force_authenticate(self.admin)
        response = self.client.patch(self.detail_url, {"stock": 0})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 0)

    def test_admin_can_deactivate(self):
        self.client.force_authenticate(self.admin)
        response = self.client.patch(self.detail_url, {"is_active": False})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.product.refresh_from_db()
        self.assertFalse(self.product.is_active)

    def test_admin_put_replaces(self):
        self.client.force_authenticate(self.admin)
        payload = self._payload(name="Ноутбук Pro", price="60000.00", stock=4)
        response = self.client.put(self.detail_url, payload)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.product.refresh_from_db()
        self.assertEqual(self.product.name, "Ноутбук Pro")
        self.assertEqual(self.product.price, Decimal("60000.00"))

    def test_admin_patch_negative_price_rejected(self):
        self.client.force_authenticate(self.admin)
        response = self.client.patch(self.detail_url, {"price": "-5.00"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class ProductDeleteApiTests(ProductApiTestBase):
    def test_anonymous_forbidden(self):
        response = self.client.delete(self.detail_url)
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )
        self.assertTrue(Product.objects.filter(pk=self.product.pk).exists())

    def test_regular_user_forbidden(self):
        self.client.force_authenticate(self.user)
        response = self.client.delete(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Product.objects.filter(pk=self.product.pk).exists())

    def test_admin_can_delete(self):
        self.client.force_authenticate(self.admin)
        response = self.client.delete(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Product.objects.filter(pk=self.product.pk).exists())
