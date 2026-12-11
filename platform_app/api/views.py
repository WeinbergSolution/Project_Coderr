"""API views for platform information endpoints."""

from django.db.models import Avg, Count
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from auth_app.models import Profile
from offers_app.models import Offer
from reviews_app.models import Review

from .serializers import BaseInfoSerializer


class BaseInfoView(generics.GenericAPIView):
    """Provide publicly accessible platform statistics."""

    serializer_class = BaseInfoSerializer
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, *args, **kwargs):
        """Return aggregated platform statistics."""
        statistics = self.get_statistics()
        serializer = self.get_serializer(statistics)
        return Response(serializer.data)

    def get_statistics(self):
        """Collect review, business profile, and offer statistics."""
        review_statistics = Review.objects.aggregate(
            review_count=Count("id"),
            average_rating=Avg("rating"),
        )
        return {
            "review_count": review_statistics["review_count"],
            "average_rating": round(
                review_statistics["average_rating"] or 0.0, 1
            ),
            "business_profile_count": self.get_business_profile_count(),
            "offer_count": Offer.objects.count(),
        }

    def get_business_profile_count(self):
        """Count all registered business profiles."""
        return Profile.objects.filter(
            type=Profile.ProfileType.BUSINESS
        ).count()
