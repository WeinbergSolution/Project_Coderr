"""Serializers for order endpoints."""

from django.db import transaction
from rest_framework import serializers
from rest_framework.exceptions import NotFound

from offers_app.models import OfferDetail
from orders_app.models import Order


class OrderSerializer(serializers.ModelSerializer):
    """Serialize complete order information."""

    price = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        coerce_to_string=False,
        read_only=True,
    )

    class Meta:
        """Define the order response fields."""

        model = Order
        fields = (
            "id",
            "customer_user",
            "business_user",
            "title",
            "revisions",
            "delivery_time_in_days",
            "price",
            "features",
            "offer_type",
            "status",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class OrderCreateSerializer(serializers.Serializer):
    """Validate and create orders from existing offer packages."""

    offer_detail_id = serializers.IntegerField(min_value=1)

    def validate_offer_detail_id(self, value):
        """Retrieve the requested offer package or return not found."""
        try:
            return OfferDetail.objects.select_related("offer").get(pk=value)
        except OfferDetail.DoesNotExist as exc:
            raise NotFound(
                "The specified offer package does not exist."
            ) from exc

    @transaction.atomic
    def create(self, validated_data):
        """Create an order using the selected package information."""
        detail = validated_data["offer_detail_id"]
        return Order.objects.create(
            customer_user=self.context["request"].user,
            business_user=detail.offer.user,
            **self.get_package_data(detail),
        )

    def get_package_data(self, detail):
        """Return a snapshot of the selected offer package."""
        return {
            "title": detail.title,
            "revisions": detail.revisions,
            "delivery_time_in_days": detail.delivery_time_in_days,
            "price": detail.price,
            "features": detail.features,
            "offer_type": detail.offer_type,
        }

    def to_representation(self, instance):
        """Return the complete order response after creation."""
        return OrderSerializer(instance, context=self.context).data


class OrderUpdateSerializer(serializers.ModelSerializer):
    """Validate and update the status of an existing order."""

    status = serializers.ChoiceField(choices=Order.Status.choices)

    class Meta:
        """Define the writable order status field."""

        model = Order
        fields = ("status",)

    def validate(self, attrs):
        """Reject unauthorized fields and missing status values."""
        invalid_fields = set(self.initial_data) - {"status"}
        if invalid_fields:
            raise serializers.ValidationError(
                {
                    field: "This field cannot be modified."
                    for field in sorted(invalid_fields)
                }
            )
        if "status" not in attrs:
            raise serializers.ValidationError(
                {"status": "This field is required."}
            )
        return attrs

    def to_representation(self, instance):
        """Return the complete order response after updating."""
        return OrderSerializer(instance, context=self.context).data
