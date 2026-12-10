"""Serializers for offers and offer details."""

from rest_framework import serializers

from offers_app.models import OfferDetail


class OfferDetailSerializer(serializers.ModelSerializer):
    """Serialize and validate individual offer packages."""

    price = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        coerce_to_string=False,
        min_value=0,
    )
    features = serializers.ListField(
        child=serializers.CharField(),
    )

    class Meta:
        """Define the offer detail serializer fields."""

        model = OfferDetail
        fields = (
            "id",
            "title",
            "revisions",
            "delivery_time_in_days",
            "price",
            "features",
            "offer_type",
        )
        read_only_fields = ("id",)
