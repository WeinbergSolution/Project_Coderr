"""Serializers for authentication and user profiles."""

from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.db import transaction

from rest_framework import serializers

from auth_app.models import Profile

from django.contrib.auth import authenticate


class RegistrationSerializer(serializers.ModelSerializer):
    """Validate registration data and create a user profile."""

    password = serializers.CharField(
        write_only=True,
        validators=[validate_password],
    )
    repeated_password = serializers.CharField(write_only=True)
    email = serializers.EmailField(required=True)
    type = serializers.ChoiceField(
        choices=Profile.ProfileType.choices,
        write_only=True,
    )

    class Meta:
        """Define the registration serializer fields."""

        model = User
        fields = (
            "username",
            "email",
            "password",
            "repeated_password",
            "type",
        )

    def validate_email(self, value):
        """Ensure that the email address is not already registered."""
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                "This email address is already registered."
            )
        return value

    def validate(self, attrs):
        """Ensure that both passwords match."""
        if attrs["password"] != attrs["repeated_password"]:
            raise serializers.ValidationError(
                {"repeated_password": "Passwords do not match."}
            )
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        """Create a user and the associated profile."""
        profile_type = validated_data.pop("type")
        validated_data.pop("repeated_password")
        user = User.objects.create_user(**validated_data)
        Profile.objects.create(user=user, type=profile_type)
        return user


class LoginSerializer(serializers.Serializer):
    """Validate user credentials for authentication."""

    username = serializers.CharField()
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )

    def validate(self, attrs):
        """Authenticate the user with the provided credentials."""
        user = authenticate(
            username=attrs["username"],
            password=attrs["password"],
        )
        if user is None:
            raise serializers.ValidationError("Invalid username or password.")
        attrs["user"] = user
        return attrs


class ProfileSerializer(serializers.ModelSerializer):
    """Serialize profile data and associated user information."""

    user = serializers.IntegerField(source="user.id", read_only=True)
    username = serializers.CharField(
        source="user.username",
        read_only=True,
    )
    first_name = serializers.CharField(
        source="user.first_name",
        required=False,
        allow_blank=True,
        max_length=150,
    )
    last_name = serializers.CharField(
        source="user.last_name",
        required=False,
        allow_blank=True,
        max_length=150,
    )
    email = serializers.EmailField(
        source="user.email",
        required=False,
    )

    class Meta:
        """Define the profile serializer fields."""

        model = Profile
        fields = (
            "user",
            "username",
            "first_name",
            "last_name",
            "file",
            "location",
            "tel",
            "description",
            "working_hours",
            "type",
            "email",
            "created_at",
        )
        read_only_fields = ("type", "created_at")

    def validate_email(self, value):
        """Prevent the use of another user's email address."""
        users = User.objects.filter(email__iexact=value)
        users = users.exclude(pk=self.instance.user_id)
        if users.exists():
            raise serializers.ValidationError(
                "This email address is already registered."
            )
        return value

    @transaction.atomic
    def update(self, instance, validated_data):
        """Update profile data and associated user information."""
        user_data = validated_data.pop("user", {})
        self.update_user(instance.user, user_data)
        return super().update(instance, validated_data)

    def update_user(self, user, validated_data):
        """Update the writable fields of the associated user."""
        for field, value in validated_data.items():
            setattr(user, field, value)
        if validated_data:
            user.save(update_fields=list(validated_data))


class BusinessProfileSerializer(ProfileSerializer):
    """Serialize public information about business profiles."""

    class Meta(ProfileSerializer.Meta):
        """Define the business profile response fields."""

        fields = (
            "user",
            "username",
            "first_name",
            "last_name",
            "file",
            "location",
            "tel",
            "description",
            "working_hours",
            "type",
        )
        read_only_fields = fields


class CustomerProfileSerializer(ProfileSerializer):
    """Serialize public information about customer profiles."""

    uploaded_at = serializers.DateTimeField(
        source="created_at",
        read_only=True,
    )

    class Meta(ProfileSerializer.Meta):
        """Define the customer profile response fields."""

        fields = (
            "user",
            "username",
            "first_name",
            "last_name",
            "file",
            "uploaded_at",
            "type",
        )
        read_only_fields = fields
