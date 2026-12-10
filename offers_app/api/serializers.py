"""Serializers for offers and offer details."""

from django.contrib.auth.models import User

from rest_framework import serializers

from offers_app.models import Offer, OfferDetail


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


class OfferUserSerializer(serializers.ModelSerializer):
    """Serialize public information about an offer creator."""

    class Meta:
        """Define the public user fields."""

        model = User
        fields = (
            "first_name",
            "last_name",
            "username",
        )
        read_only_fields = fields


class OfferDetailLinkSerializer(serializers.ModelSerializer):
    """Serialize links to individual offer packages."""

    url = serializers.SerializerMethodField()

    class Meta:
        """Define the offer detail reference fields."""

        model = OfferDetail
        fields = ("id", "url")
        read_only_fields = fields

    def get_url(self, obj):
        """Return the relative URL of an offer package."""
        return f"/offerdetails/{obj.pk}/"


class OfferListSerializer(serializers.ModelSerializer):
    """Serialize offers for the public offer list endpoint."""

    details = OfferDetailLinkSerializer(many=True, read_only=True)
    min_price = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        coerce_to_string=False,
        read_only=True,
    )
    min_delivery_time = serializers.IntegerField(read_only=True)
    user_details = OfferUserSerializer(source="user", read_only=True)

    class Meta:
        """Define the offer list response fields."""

        model = Offer
        fields = (
            "id",
            "user",
            "title",
            "image",
            "description",
            "created_at",
            "updated_at",
            "details",
            "min_price",
            "min_delivery_time",
            "user_details",
        )
        read_only_fields = fields
