from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    email = models.EmailField(
        "Электронная почта",
        unique=True,
        blank=False,
    )
    balance = models.DecimalField("Баланс", max_digits=12, decimal_places=2, default=0)

    class Meta:
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"


class BalanceTransaction(models.Model):
    class Type(models.TextChoices):
        TOP_UP = "top_up", "Пополнение"
        ORDER_PAYMENT = "order_payment", "Оплата заказа"
        REFUND = "refund", "Возврат"

    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="balance_transactions",
    )
    amount = models.DecimalField("Сумма", max_digits=12, decimal_places=2)
    type = models.CharField("Тип операции", max_length=20, choices=Type)
    order = models.ForeignKey(
        "orders.Order",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="balance_transactions",
    )
    created_at = models.DateTimeField("Дата создания", auto_now_add=True)

    def __str__(self):
        return f"{self.user} | {self.type} | {self.amount}"
