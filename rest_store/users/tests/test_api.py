from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from users.models import BalanceTransaction

User = get_user_model()


class RegisterApiTests(APITestCase):
    def setUp(self):
        self.url = reverse("users:register")

    def _payload(self, **overrides):
        data = {
            "username": "newbie",
            "email": "newbie@example.com",
            "password": "StrongPass123!",
            "first_name": "Иван",
            "last_name": "Иванов",
        }
        data.update(overrides)
        return data

    def test_register_success(self):
        response = self.client.post(self.url, self._payload())
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertNotIn("password", response.data)
        user = User.objects.get(username="newbie")
        self.assertEqual(user.email, "newbie@example.com")
        self.assertEqual(user.balance, Decimal("0.00"))
        self.assertTrue(user.is_active)

    def test_password_is_hashed(self):
        self.client.post(self.url, self._payload())
        user = User.objects.get(username="newbie")
        self.assertNotEqual(user.password, "StrongPass123!")
        self.assertTrue(user.check_password("StrongPass123!"))

    def test_duplicate_username_rejected(self):
        User.objects.create_user(username="newbie", password="x")
        response = self.client.post(self.url, self._payload())
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("username", response.data)

    def test_duplicate_email_rejected(self):
        User.objects.create_user(
            username="other",
            email="newbie@example.com",
            password="x",
        )
        response = self.client.post(self.url, self._payload())
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)

    def test_short_password_rejected(self):
        response = self.client.post(self.url, self._payload(password="123"))
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", response.data)

    def test_common_password_rejected(self):
        response = self.client.post(
            self.url,
            self._payload(password="password"),
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_missing_email_rejected(self):
        payload = self._payload()
        del payload["email"]
        response = self.client.post(self.url, payload)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)

    def test_missing_password_rejected(self):
        payload = self._payload()
        del payload["password"]
        response = self.client.post(self.url, payload)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_user_can_login_after_register(self):
        self.client.post(self.url, self._payload())
        login = self.client.post(
            reverse("users:login"),
            {
                "username": "newbie",
                "password": "StrongPass123!",
            },
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        self.assertIn("access", login.data)


class LoginApiTests(APITestCase):
    def setUp(self):
        self.url = reverse("users:login")
        self.user = User.objects.create_user(
            username="buyer",
            email="buyer@example.com",
            password="StrongPass123!",
        )

    def test_login_returns_tokens(self):
        response = self.client.post(
            self.url,
            {
                "username": "buyer",
                "password": "StrongPass123!",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    def test_login_wrong_password(self):
        response = self.client.post(
            self.url,
            {
                "username": "buyer",
                "password": "Wrong",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_login_unknown_user(self):
        response = self.client.post(
            self.url,
            {
                "username": "ghost",
                "password": "StrongPass123!",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_login_inactive_user_rejected(self):
        self.user.is_active = False
        self.user.save()
        response = self.client.post(
            self.url,
            {
                "username": "buyer",
                "password": "StrongPass123!",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_token_refresh(self):
        login = self.client.post(
            self.url,
            {
                "username": "buyer",
                "password": "StrongPass123!",
            },
        )
        refresh = login.data["refresh"]
        response = self.client.post(
            reverse("users:token-refresh"),
            {"refresh": refresh},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)

    def test_access_token_grants_api_access(self):
        login = self.client.post(
            self.url,
            {
                "username": "buyer",
                "password": "StrongPass123!",
            },
        )
        access = login.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        response = self.client.get(reverse("users:me"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_invalid_token_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer garbage")
        response = self.client.get(reverse("users:me"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class MeApiTests(APITestCase):
    def setUp(self):
        self.url = reverse("users:me")
        self.user = User.objects.create_user(
            username="buyer",
            email="buyer@example.com",
            password="StrongPass123!",
            balance=Decimal("1000.00"),
        )

    def test_requires_auth(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_get_profile(self):
        self.client.force_authenticate(self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["email"], "buyer@example.com")
        self.assertEqual(Decimal(response.data["balance"]), Decimal("1000.00"))
        self.assertNotIn("password", response.data)

    def test_update_names(self):
        self.client.force_authenticate(self.user)
        response = self.client.patch(
            self.url,
            {
                "first_name": "Пётр",
                "last_name": "Петров",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Пётр")
        self.assertEqual(self.user.last_name, "Петров")

    def test_cannot_update_balance_via_me(self):
        self.client.force_authenticate(self.user)
        self.client.patch(self.url, {"balance": "999999.00"})
        self.user.refresh_from_db()
        self.assertEqual(self.user.balance, Decimal("1000.00"))

    def test_cannot_update_email_via_me(self):
        self.client.force_authenticate(self.user)
        self.client.patch(self.url, {"email": "hacked@example.com"})
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "buyer@example.com")


class TopUpApiTests(APITestCase):
    def setUp(self):
        self.url = reverse("users:top-up")
        self.user = User.objects.create_user(
            username="buyer",
            email="buyer@example.com",
            password="StrongPass123!",
            balance=Decimal("0.00"),
        )

    def test_requires_auth(self):
        response = self.client.post(self.url, {"amount": "100.00"})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_top_up_success(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(self.url, {"amount": "500.00"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(response.data["balance"]), Decimal("500.00"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.balance, Decimal("500.00"))

    def test_top_up_creates_transaction(self):
        self.client.force_authenticate(self.user)
        self.client.post(self.url, {"amount": "500.00"})
        tx = BalanceTransaction.objects.get(user=self.user)
        self.assertEqual(tx.amount, Decimal("500.00"))
        self.assertEqual(tx.type, BalanceTransaction.Type.TOP_UP)

    def test_top_up_zero_rejected(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(self.url, {"amount": "0.00"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_top_up_negative_rejected(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(self.url, {"amount": "-100.00"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_top_up_missing_amount_rejected(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(self.url, {})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_top_up_only_affects_current_user(self):
        other = User.objects.create_user(
            username="other",
            email="other@example.com",
            password="StrongPass123!",
            balance=Decimal("0.00"),
        )
        self.client.force_authenticate(self.user)
        self.client.post(self.url, {"amount": "500.00"})
        other.refresh_from_db()
        self.assertEqual(other.balance, Decimal("0.00"))
        self.assertFalse(BalanceTransaction.objects.filter(user=other).exists())

    def test_top_up_multiple_times(self):
        self.client.force_authenticate(self.user)
        self.client.post(self.url, {"amount": "100.00"})
        self.client.post(self.url, {"amount": "250.00"})
        self.user.refresh_from_db()
        self.assertEqual(self.user.balance, Decimal("350.00"))
        self.assertEqual(
            BalanceTransaction.objects.filter(user=self.user).count(),
            2,
        )
