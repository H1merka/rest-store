from decimal import Decimal

from django.db import transaction
from rest_framework.exceptions import ValidationError

from .models import User, BalanceTransaction


def top_up_balance(user: User, amount: Decimal) -> User:
    if amount <= 0:
        raise ValidationError({"amount": "Сумма должна быть больше нуля."})

    with transaction.atomic():
        locked = User.objects.select_for_update().get(pk=user.pk)
        locked.balance += amount
        locked.save(update_fields=["balance"])
        BalanceTransaction.objects.create(
            user=locked,
            amount=amount,
            type=BalanceTransaction.Type.TOP_UP,
        )
    user.refresh_from_db(fields=["balance"])
    return user
