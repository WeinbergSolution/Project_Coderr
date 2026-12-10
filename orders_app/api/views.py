"""API views for order endpoints."""

from django.db.models import Q
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from orders_app.models import Order

from .permissions import (
    IsBusinessUser,
    IsCustomerOrReadOnly,
    IsOrderBusinessOwner,
)
from .serializers import (
    OrderCreateSerializer,
    OrderSerializer,
    OrderUpdateSerializer,
)


class OrderListCreateView(generics.ListCreateAPIView):
    """List related orders and allow customers to create orders."""

    permission_classes = [IsCustomerOrReadOnly]
    pagination_class = None
    filter_backends = []

    def get_queryset(self):
        """Return orders associated with the authenticated user."""
        user = self.request.user
        return Order.objects.filter(
            Q(customer_user=user) | Q(business_user=user)
        ).order_by("-created_at", "-pk")

    def get_serializer_class(self):
        """Select the serializer based on the request method."""
        if self.request.method == "POST":
            return OrderCreateSerializer
        return OrderSerializer


class OrderUpdateView(generics.UpdateAPIView):
    """Allow assigned business users to update order statuses."""

    queryset = Order.objects.all()
    serializer_class = OrderUpdateSerializer
    permission_classes = [
        IsAuthenticated,
        IsBusinessUser,
        IsOrderBusinessOwner,
    ]
    http_method_names = ["patch", "options"]
    filter_backends = []
