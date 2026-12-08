from django.db import models
from django.core.validators import MinValueValidator


class Product(models.Model):
    name = models.CharField(
        "Название",
        max_length=100
    )
    description = models.TextField(
        "Описание"
    )
    price = models.DecimalField(
        "Цена",
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)]
    )
    stock = models.IntegerField(
        "Остаток на складе",
        default=0
    )
    is_active = models.BooleanField(
        "Активен",
        default=True
    )
    created_at = models.DateTimeField(
        "Время создания",
        auto_now_add=True
    )

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Товар"
        verbose_name_plural = "Товары"
