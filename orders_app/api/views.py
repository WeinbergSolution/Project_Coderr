"""API views for order endpoints."""

from django.db.models import Q
from rest_framework import generics

from orders_app.models import Order

from .permissions import IsCustomerOrReadOnly
from .serializers import OrderCreateSerializer, OrderSerializer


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
