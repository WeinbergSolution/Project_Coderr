"""API views for order endpoints."""

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from auth_app.models import Profile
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


class OrderCountBaseView(APIView):
    """Provide shared functionality for order count endpoints."""

    permission_classes = [IsAuthenticated]
    order_status = None
    response_field = None

    def get(self, request, business_user_id):
        """Return the number of orders matching the configured status."""
        self.get_business_profile(business_user_id)
        count = Order.objects.filter(
            business_user_id=business_user_id,
            status=self.order_status,
        ).count()
        return Response({self.response_field: count})

    def get_business_profile(self, business_user_id):
        """Retrieve an existing business profile or return not found."""
        return get_object_or_404(
            Profile,
            user_id=business_user_id,
            type=Profile.ProfileType.BUSINESS,
        )


class OrderCountView(OrderCountBaseView):
    """Count orders currently in progress for a business user."""

    order_status = Order.Status.IN_PROGRESS
    response_field = "order_count"


class CompletedOrderCountView(OrderCountBaseView):
    """Count completed orders for a business user."""

    order_status = Order.Status.COMPLETED
    response_field = "completed_order_count"
