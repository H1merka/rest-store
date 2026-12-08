from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse
from products.models import Product
from rest_framework import status
from rest_framework.test import APITestCase

from cart.models import CartProduct

User = get_user_model()


class CartApiTestBase(APITestCase):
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
        self.other_product = Product.objects.create(
            name="Мышь",
            description="Простая",
            price=Decimal("1000.00"),
            stock=5,
            is_active=True,
        )


class CartDetailApiTests(CartApiTestBase):
    def test_requires_auth(self):
        response = self.client.get(reverse("cart:detail"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_empty_cart(self):
        self.client.force_authenticate(self.user)
        response = self.client.get(reverse("cart:detail"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["items"], [])
        self.assertEqual(response.data["total"], "0")

    def test_cart_with_items_and_total(self):
        self.client.force_authenticate(self.user)
        self.client.post(
            reverse("cart:cart-item-list"),
            {
                "product": self.product.pk,
                "quantity": 2,
            },
        )
        self.client.post(
            reverse("cart:cart-item-list"),
            {
                "product": self.other_product.pk,
                "quantity": 3,
            },
        )

        response = self.client.get(reverse("cart:detail"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["items"]), 2)
        self.assertEqual(Decimal(response.data["total"]), Decimal(103000))

    def test_cart_is_isolated_per_user(self):
        self.client.force_authenticate(self.user)
        self.client.post(
            reverse("cart:cart-item-list"),
            {
                "product": self.product.pk,
                "quantity": 1,
            },
        )

        self.client.force_authenticate(self.other_user)
        response = self.client.get(reverse("cart:detail"))
        self.assertEqual(response.data["items"], [])
        self.assertEqual(Decimal(response.data["total"]), Decimal(0))


class CartItemCreateApiTests(CartApiTestBase):
    def setUp(self):
        super().setUp()
        self.url = reverse("cart:cart-item-list")

    def test_requires_auth(self):
        response = self.client.post(
            self.url,
            {
                "product": self.product.pk,
                "quantity": 1,
            },
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_add_product_success(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(
            self.url,
            {
                "product": self.product.pk,
                "quantity": 2,
            },
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["product"], self.product.pk)
        self.assertEqual(response.data["quantity"], 2)
        self.assertEqual(
            CartProduct.objects.filter(cart__user=self.user).count(),
            1,
        )

    def test_add_same_product_twice_sums_quantity(self):
        self.client.force_authenticate(self.user)
        self.client.post(self.url, {"product": self.product.pk, "quantity": 2})
        response = self.client.post(
            self.url,
            {
                "product": self.product.pk,
                "quantity": 3,
            },
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["quantity"], 5)
        self.assertEqual(
            CartProduct.objects.filter(cart__user=self.user).count(),
            1,
        )

    def test_reject_zero_quantity(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(
            self.url,
            {
                "product": self.product.pk,
                "quantity": 0,
            },
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_reject_quantity_above_stock(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(
            self.url,
            {
                "product": self.product.pk,
                "quantity": 999,
            },
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_reject_when_sum_exceeds_stock(self):
        self.client.force_authenticate(self.user)
        self.client.post(self.url, {"product": self.product.pk, "quantity": 8})
        response = self.client.post(
            self.url,
            {
                "product": self.product.pk,
                "quantity": 5,
            },
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_reject_unknown_product(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(
            self.url,
            {
                "product": 999999,
                "quantity": 1,
            },
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class CartItemListApiTests(CartApiTestBase):
    def setUp(self):
        super().setUp()
        self.url = reverse("cart:cart-item-list")

    def test_requires_auth(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_returns_only_own_items(self):
        self.client.force_authenticate(self.user)
        self.client.post(self.url, {"product": self.product.pk, "quantity": 1})
        self.client.post(self.url, {"product": self.other_product.pk, "quantity": 1})

        self.client.force_authenticate(self.other_user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])


class CartItemRetrieveApiTests(CartApiTestBase):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.user)
        response = self.client.post(
            reverse("cart:cart-item-list"),
            {"product": self.product.pk, "quantity": 2},
        )
        self.item_id = response.data["id"]

    def test_own_item_visible(self):
        response = self.client.get(
            reverse("cart:cart-item-detail", args=[self.item_id]),
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["quantity"], 2)

    def test_other_user_cannot_see_item(self):
        self.client.force_authenticate(self.other_user)
        response = self.client.get(
            reverse("cart:cart-item-detail", args=[self.item_id]),
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class CartItemUpdateApiTests(CartApiTestBase):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.user)
        response = self.client.post(
            reverse("cart:cart-item-list"),
            {"product": self.product.pk, "quantity": 2},
        )
        self.item_id = response.data["id"]
        self.url = reverse("cart:cart-item-detail", args=[self.item_id])

    def test_change_quantity_success(self):
        response = self.client.patch(self.url, {"quantity": 7})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["quantity"], 7)
        self.assertEqual(
            CartProduct.objects.get(pk=self.item_id).quantity,
            7,
        )

    def test_change_quantity_to_zero_rejected(self):
        response = self.client.patch(self.url, {"quantity": 0})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_change_quantity_above_stock_rejected(self):
        response = self.client.patch(self.url, {"quantity": 11})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_other_user_cannot_update(self):
        self.client.force_authenticate(self.other_user)
        response = self.client.patch(self.url, {"quantity": 5})
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class CartItemDeleteApiTests(CartApiTestBase):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.user)
        response = self.client.post(
            reverse("cart:cart-item-list"),
            {"product": self.product.pk, "quantity": 2},
        )
        self.item_id = response.data["id"]
        self.url = reverse("cart:cart-item-detail", args=[self.item_id])

    def test_delete_success(self):
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(CartProduct.objects.filter(pk=self.item_id).exists())

    def test_delete_removes_only_target_item(self):
        self.client.post(
            reverse("cart:cart-item-list"),
            {"product": self.other_product.pk, "quantity": 1},
        )
        self.client.delete(self.url)
        self.assertEqual(
            CartProduct.objects.filter(cart__user=self.user).count(),
            1,
        )

    def test_other_user_cannot_delete(self):
        self.client.force_authenticate(self.other_user)
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(CartProduct.objects.filter(pk=self.item_id).exists())
