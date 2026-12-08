from django.conf import settings
from django.db import models
from products.models import Product


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Ожидает оплаты"
        PAID = "paid", "Оплачен"
        SHIPPED = "shipped", "Отправлен"
        CANCELLED = "cancelled", "Отменен"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=Status,
        default=Status.PENDING,
    )
    total = models.DecimalField("Общая стоимость", max_digits=10, decimal_places=2)
    created_at = models.DateTimeField("Время создания", auto_now_add=True)

    def __str__(self):
        return f"Заказ #{self.pk} ({self.status})"

    class Meta:
        verbose_name = "Заказ"
        verbose_name_plural = "Заказы"


class OrderProduct(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="order_items",
    )
    product_name = models.CharField("Название на момент заказа", max_length=200)
    price = models.DecimalField(
        "Цена на момент заказа",
        max_digits=10,
        decimal_places=2,
    )
    quantity = models.PositiveIntegerField("Количество")

    def __str__(self):
        return f"{self.product_name} × {self.quantity}"

    class Meta:
        verbose_name = "Позиция заказа"
        verbose_name_plural = "Позиции заказа"
