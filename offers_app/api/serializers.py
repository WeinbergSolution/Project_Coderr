"""Serializers for offers and offer details."""

from django.contrib.auth.models import User
from django.db import transaction
from rest_framework import serializers
from rest_framework.reverse import reverse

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


class OfferDetailAbsoluteLinkSerializer(OfferDetailLinkSerializer):
    """Serialize absolute URLs for individual offer packages."""

    def get_url(self, obj):
        """Return the absolute URL of an offer package."""
        return reverse(
            "offer-detail",
            kwargs={"pk": obj.pk},
            request=self.context.get("request"),
        )


class OfferRetrieveSerializer(OfferListSerializer):
    """Serialize an individual offer with absolute package URLs."""

    details = OfferDetailAbsoluteLinkSerializer(
        many=True,
        read_only=True,
    )

    class Meta(OfferListSerializer.Meta):
        """Define the individual offer response fields."""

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
        )
        read_only_fields = fields


class OfferWriteSerializer(serializers.ModelSerializer):
    """Create and update offers with nested offer packages."""

    details = OfferDetailSerializer(many=True)

    class Meta:
        """Define the writable offer fields."""

        model = Offer
        fields = (
            "id",
            "title",
            "image",
            "description",
            "details",
        )
        read_only_fields = ("id",)

    def validate_details(self, value):
        """Validate package types and prevent duplicate packages."""
        if any("offer_type" not in detail for detail in value):
            raise serializers.ValidationError(
                "Each package requires an offer type."
            )
        offer_types = [detail["offer_type"] for detail in value]
        if len(offer_types) != len(set(offer_types)):
            raise serializers.ValidationError(
                "Offer package types must be unique."
            )
        if self.instance is None:
            self.validate_required_packages(offer_types)
        return value

    def validate_required_packages(self, offer_types):
        """Require all available package types when creating an offer."""
        required_types = set(OfferDetail.OfferType.values)
        if set(offer_types) != required_types:
            raise serializers.ValidationError(
                "An offer requires basic, standard and premium packages."
            )

    @transaction.atomic
    def create(self, validated_data):
        """Create an offer and all associated packages atomically."""
        details = validated_data.pop("details")
        offer = Offer.objects.create(**validated_data)
        self.create_details(offer, details)
        return offer

    def create_details(self, offer, details):
        """Create the packages belonging to an offer."""
        for detail in details:
            OfferDetail.objects.create(offer=offer, **detail)

    @transaction.atomic
    def update(self, instance, validated_data):
        """Update an offer and its supplied packages atomically."""
        details = validated_data.pop("details", [])
        instance = super().update(instance, validated_data)
        self.update_details(instance, details)
        return instance

    def update_details(self, offer, details):
        """Update existing packages without changing their identities."""
        for detail in details:
            offer_type = detail.pop("offer_type")
            updated = offer.details.filter(offer_type=offer_type).update(
                **detail
            )
            if not updated:
                raise serializers.ValidationError(
                    "The specified offer package does not exist."
                )
