"""Serializers for review endpoints."""

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from rest_framework import serializers

from auth_app.models import Profile
from reviews_app.models import Review


class ReviewSerializer(serializers.ModelSerializer):
    """Serialize complete review information."""

    class Meta:
        """Define the review response fields."""

        model = Review
        fields = (
            "id",
            "business_user",
            "reviewer",
            "rating",
            "description",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class ReviewCreateSerializer(serializers.ModelSerializer):
    """Validate and create reviews for business users."""

    business_user = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(
            profile__type=Profile.ProfileType.BUSINESS,
        )
    )

    class Meta:
        """Define the writable review creation fields."""

        model = Review
        fields = (
            "business_user",
            "rating",
            "description",
        )
        validators = []

    def validate(self, attrs):
        """Prevent duplicate reviews for the same business user."""
        reviewer = self.context["request"].user
        if Review.objects.filter(
            reviewer=reviewer,
            business_user=attrs["business_user"],
        ).exists():
            raise serializers.ValidationError(
                "You have already reviewed this business user."
            )
        return attrs

    def create(self, validated_data):
        """Create a review assigned to the authenticated customer."""
        try:
            with transaction.atomic():
                return Review.objects.create(
                    reviewer=self.context["request"].user,
                    **validated_data,
                )
        except IntegrityError as exc:
            raise serializers.ValidationError(
                "The review could not be created."
            ) from exc

    def to_representation(self, instance):
        """Return the complete review response after creation."""
        return ReviewSerializer(instance, context=self.context).data


class ReviewUpdateSerializer(serializers.ModelSerializer):
    """Validate and update existing reviews."""

    class Meta:
        """Define the writable review update fields."""

        model = Review
        fields = (
            "rating",
            "description",
        )

    def validate(self, attrs):
        """Reject unauthorized fields and empty updates."""
        invalid_fields = set(self.initial_data) - set(self.Meta.fields)
        if invalid_fields:
            raise serializers.ValidationError(
                {
                    field: "This field cannot be modified."
                    for field in sorted(invalid_fields)
                }
            )
        if not attrs:
            raise serializers.ValidationError(
                "At least one writable field is required."
            )
        return attrs

    def to_representation(self, instance):
        """Return the complete review response after updating."""
        return ReviewSerializer(instance, context=self.context).data
