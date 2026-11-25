"""API views for authentication and user profiles."""

from django.db import transaction

from rest_framework import generics, status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .serializers import RegistrationSerializer


class RegistrationView(generics.CreateAPIView):
    """Register a new user and return an authentication token."""

    serializer_class = RegistrationSerializer
    permission_classes = [AllowAny]
    authentication_classes = []

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        """Create a user and return the registration response."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        token = Token.objects.create(user=user)
        return Response(
            self.get_response_data(user, token),
            status=status.HTTP_201_CREATED,
        )

    def get_response_data(self, user, token):
        """Build the authentication response data."""
        return {
            "token": token.key,
            "username": user.username,
            "email": user.email,
            "user_id": user.pk,
        }
