"""API views for review endpoints."""

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, generics

from reviews_app.models import Review

from .filters import ReviewFilter
from .permissions import IsCustomerOrReadOnly
from .serializers import (
    ReviewCreateSerializer,
    ReviewSerializer,
)


class ReviewListCreateView(generics.ListCreateAPIView):
    """List reviews and allow customers to create reviews."""

    queryset = Review.objects.all()
    permission_classes = [IsCustomerOrReadOnly]
    pagination_class = None
    filter_backends = [
        DjangoFilterBackend,
        filters.OrderingFilter,
    ]
    filterset_class = ReviewFilter
    ordering_fields = ("updated_at", "rating")
    ordering = ("-updated_at", "-pk")

    def get_serializer_class(self):
        """Select the serializer based on the request method."""
        if self.request.method == "POST":
            return ReviewCreateSerializer
        return ReviewSerializer
