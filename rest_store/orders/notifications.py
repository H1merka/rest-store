import logging

from django.core.mail import send_mail

logger = logging.getLogger("orders")


def notify_order_created(order) -> None:
    message = (
        f"Заказ #{order.pk} | {order.user.email} | "
        f"сумма {order.total} | позиций: {order.items.count()}"
    )
    logger.info(message)
    send_mail(
        subject=f"Заказ #{order.pk} оформлен",
        message=f"Спасибо! Сумма заказа: {order.total}.",
        from_email=None,             # возьмётся DEFAULT_FROM_EMAIL
        recipient_list=[order.user.email],
        fail_silently=True,
    )
