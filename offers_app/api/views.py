"""API views for offers and offer details."""

from django.db.models import Min
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, generics

from offers_app.models import Offer

from .filters import OfferFilter
from .pagination import OfferPagination
from .permissions import IsBusinessUserOrReadOnly
from .serializers import OfferListSerializer, OfferWriteSerializer


def get_offer_queryset():
    """Return offers with annotated prices and delivery times."""
    return (
        Offer.objects.select_related("user")
        .prefetch_related("details")
        .annotate(
            min_price=Min("details__price"),
            min_delivery_time=Min("details__delivery_time_in_days"),
        )
    )


class OfferListCreateView(generics.ListCreateAPIView):
    """List public offers and allow business users to create offers."""

    permission_classes = [IsBusinessUserOrReadOnly]
    pagination_class = OfferPagination
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_class = OfferFilter
    search_fields = ("title", "description")
    ordering_fields = ("updated_at", "min_price")
    ordering = ("-updated_at", "-pk")

    def get_queryset(self):
        """Return the optimized offer queryset."""
        return get_offer_queryset()

    def get_serializer_class(self):
        """Select the serializer based on the request method."""
        if self.request.method == "POST":
            return OfferWriteSerializer
        return OfferListSerializer

    def perform_create(self, serializer):
        """Assign the authenticated user as the offer owner."""
        serializer.save(user=self.request.user)
