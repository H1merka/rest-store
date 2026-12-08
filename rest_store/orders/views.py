from rest_framework import mixins, status, viewsets
from rest_framework.response import Response

from .models import Order
from .serializers import OrderSerializer
from .services import checkout


class OrderViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = OrderSerializer

    def get_queryset(self):
        return (Order.objects
                .filter(user=self.request.user)
                .prefetch_related("items")
                .order_by("-created_at"))

    def create(self, request, *args, **kwargs):
        order = checkout(request.user)
        return Response(
            self.get_serializer(order).data,
            status=status.HTTP_201_CREATED,
        )
