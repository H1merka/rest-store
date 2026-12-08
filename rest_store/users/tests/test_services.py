from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.exceptions import ValidationError

from users.models import BalanceTransaction
from users.services import top_up_balance

User = get_user_model()


class UserModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="buyer",
            email="buyer@example.com",
            password="StrongPass123!",
        )

    def test_str_returns_string(self):
        self.assertIsInstance(str(self.user), str)
        self.assertTrue(len(str(self.user)) > 0)

    def test_default_balance_is_zero(self):
        self.assertEqual(self.user.balance, Decimal("0.00"))

    def test_is_active_by_default(self):
        self.assertTrue(self.user.is_active)

    def test_is_staff_by_default(self):
        self.assertFalse(self.user.is_staff)

    def test_password_is_hashed(self):
        self.assertNotEqual(self.user.password, "StrongPass123!")
        self.assertTrue(self.user.check_password("StrongPass123!"))

    def test_created_at_is_set(self):
        self.assertIsNotNone(self.user.date_joined)


class TopUpBalanceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="buyer",
            email="buyer@example.com",
            password="StrongPass123!",
            balance=Decimal("0.00"),
        )

    def test_top_up_increases_balance(self):
        user = top_up_balance(self.user, Decimal("500.00"))
        self.assertEqual(user.balance, Decimal("500.00"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.balance, Decimal("500.00"))

    def test_top_up_creates_transaction(self):
        top_up_balance(self.user, Decimal("500.00"))
        tx = BalanceTransaction.objects.get(user=self.user)
        self.assertEqual(tx.amount, Decimal("500.00"))
        self.assertEqual(tx.type, BalanceTransaction.Type.TOP_UP)
        self.assertIsNone(tx.order)

    def test_top_up_twice_accumulates(self):
        top_up_balance(self.user, Decimal("100.00"))
        top_up_balance(self.user, Decimal("250.00"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.balance, Decimal("350.00"))
        self.assertEqual(
            BalanceTransaction.objects.filter(user=self.user).count(),
            2,
        )

    def test_top_up_zero_rejected(self):
        with self.assertRaises(ValidationError):
            top_up_balance(self.user, Decimal("0.00"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.balance, Decimal("0.00"))
        self.assertEqual(BalanceTransaction.objects.count(), 0)

    def test_top_up_negative_rejected(self):
        with self.assertRaises(ValidationError):
            top_up_balance(self.user, Decimal("-100.00"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.balance, Decimal("0.00"))
        self.assertEqual(BalanceTransaction.objects.count(), 0)

    def test_top_up_isolation_between_users(self):
        other = User.objects.create_user(
            username="other",
            email="other@example.com",
            password="StrongPass123!",
            balance=Decimal("0.00"),
        )
        top_up_balance(self.user, Decimal("100.00"))
        self.user.refresh_from_db()
        other.refresh_from_db()
        self.assertEqual(self.user.balance, Decimal("100.00"))
        self.assertEqual(other.balance, Decimal("0.00"))
        self.assertFalse(BalanceTransaction.objects.filter(user=other).exists())
