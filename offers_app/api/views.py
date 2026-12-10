"""API views for offers and offer details."""

from django.db.models import Min
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, generics
from rest_framework.permissions import IsAuthenticated

from offers_app.models import Offer, OfferDetail

from .filters import OfferFilter
from .pagination import OfferPagination
from .permissions import (
    IsBusinessUserOrReadOnly,
    IsOfferOwnerOrReadOnly,
)
from .serializers import (
    OfferDetailSerializer,
    OfferListSerializer,
    OfferRetrieveSerializer,
    OfferWriteSerializer,
)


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


class OfferRetrieveUpdateDestroyView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update and delete individual offers."""

    permission_classes = [
        IsAuthenticated,
        IsOfferOwnerOrReadOnly,
    ]
    http_method_names = ["get", "patch", "delete", "head", "options"]
    filter_backends = []

    def get_queryset(self):
        """Return the optimized offer queryset."""
        return get_offer_queryset()

    def get_serializer_class(self):
        """Select the serializer based on the request method."""
        if self.request.method == "PATCH":
            return OfferWriteSerializer
        return OfferRetrieveSerializer


class OfferDetailView(generics.RetrieveAPIView):
    """Retrieve an individual offer package."""

    queryset = OfferDetail.objects.all()
    serializer_class = OfferDetailSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = []
