from decimal import Decimal

from cart.services import add_to_cart
from django.contrib.auth import get_user_model
from django.urls import reverse
from products.models import Product
from rest_framework import status
from rest_framework.test import APITestCase

from orders.models import Order

User = get_user_model()


class OrderApiTestBase(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="buyer",
            email="buyer@example.com",
            password="pass12345",
            balance=Decimal("100000.00"),
        )
        self.other_user = User.objects.create_user(
            username="other",
            email="other@example.com",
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


class OrderCreateApiTests(OrderApiTestBase):
    def setUp(self):
        super().setUp()
        self.url = reverse("orders:order-list")

    def test_requires_auth(self):
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_create_from_cart(self):
        self.client.force_authenticate(self.user)
        add_to_cart(self.user, self.product, 2)

        response = self.client.post(self.url)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(response.data["total"]), Decimal("100000.00"))
        self.assertEqual(response.data["status"], Order.Status.PAID)
        self.assertEqual(len(response.data["items"]), 1)
        self.assertEqual(response.data["items"][0]["product_name"], "Ноутбук")

        self.user.refresh_from_db()
        self.assertEqual(self.user.balance, Decimal("0.00"))

    def test_empty_cart_returns_400(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_insufficient_balance_returns_400(self):
        self.client.force_authenticate(self.user)
        self.user.balance = Decimal("100.00")
        self.user.save()
        add_to_cart(self.user, self.product, 1)

        response = self.client.post(self.url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Order.objects.count(), 0)

    def test_insufficient_stock_returns_400(self):
        self.client.force_authenticate(self.user)
        add_to_cart(self.user, self.product, 5)
        self.product.stock = 2
        self.product.save()

        response = self.client.post(self.url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Order.objects.count(), 0)

    def test_cart_cleared_after_success(self):
        self.client.force_authenticate(self.user)
        add_to_cart(self.user, self.product, 1)
        self.client.post(self.url)

        cart_response = self.client.get(reverse("cart:detail"))
        self.assertEqual(cart_response.data["items"], [])


class OrderListApiTests(OrderApiTestBase):
    def setUp(self):
        super().setUp()
        self.url = reverse("orders:order-list")

    def test_requires_auth(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_returns_only_own_orders(self):
        self.client.force_authenticate(self.user)
        add_to_cart(self.user, self.product, 1)
        self.client.post(self.url)

        self.client.force_authenticate(self.other_user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_own_orders_listed(self):
        self.client.force_authenticate(self.user)

        add_to_cart(self.user, self.product, 1)
        self.client.post(self.url)                 

        add_to_cart(self.user, self.product, 1)    
        self.client.post(self.url)                 

        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)


class OrderRetrieveApiTests(OrderApiTestBase):
    def setUp(self):
        super().setUp()
        add_to_cart(self.user, self.product, 2)
        self.client.force_authenticate(self.user)
        response = self.client.post(reverse("orders:order-list"))
        self.order_id = response.data["id"]

    def test_own_order_visible(self):
        response = self.client.get(
            reverse("orders:order-detail", args=[self.order_id]),
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.order_id)
        self.assertEqual(len(response.data["items"]), 1)
        self.assertEqual(response.data["items"][0]["quantity"], 2)

    def test_other_user_cannot_see_order(self):
        self.client.force_authenticate(self.other_user)
        response = self.client.get(
            reverse("orders:order-detail", args=[self.order_id]),
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_read_only_fields_ignored_on_create(self):
        self.user.balance = Decimal("50000.00")
        self.user.save()
        add_to_cart(self.user, self.product, 1)
        response = self.client.post(
            reverse("orders:order-list"),
            {"total": "1.00", "status": "pending"},
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(response.data["total"]), Decimal("50000.00"))
        self.assertEqual(response.data["status"], Order.Status.PAID)
