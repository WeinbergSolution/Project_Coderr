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
