"""Tests for offer and offer detail endpoints."""

from decimal import Decimal

from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from auth_app.models import Profile
from offers_app.models import Offer, OfferDetail


class OfferTestBase(APITestCase):
    """Provide shared test data for offer endpoint tests."""

    def setUp(self):
        """Initialize users, offers and endpoint URLs."""
        self.business = self.create_user("business", "business")
        self.customer = self.create_user("customer", "customer")
        self.other_business = self.create_user("other_business", "business")
        self.offer = self.create_offer(self.business)
        self.list_url = reverse("offer-list")
        self.retrieve_url = reverse("offer-retrieve", args=[self.offer.pk])

    def create_user(self, username, profile_type):
        """Create a user with a profile and authentication token."""
        user = User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            password="SecurePassword123!",
        )
        Profile.objects.create(user=user, type=profile_type)
        Token.objects.create(user=user)
        return user

    def authenticate(self, user):
        """Authenticate requests using the user's token."""
        token = Token.objects.get(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def create_offer(self, user, title="Website Design"):
        """Create an offer with all required packages."""
        offer = Offer.objects.create(
            user=user,
            title=title,
            description="Professional website development",
        )
        for detail in self.get_offer_details():
            OfferDetail.objects.create(offer=offer, **detail)
        return offer

    def get_offer_details(self):
        """Return valid data for all three offer packages."""
        return [
            self.get_package_data("basic", 100, 7),
            self.get_package_data("standard", 200, 10),
            self.get_package_data("premium", 350, 14),
        ]

    def get_package_data(self, offer_type, price, delivery_time):
        """Return valid data for an individual offer package."""
        return {
            "title": f"{offer_type.capitalize()} Package",
            "revisions": 3,
            "delivery_time_in_days": delivery_time,
            "price": price,
            "features": ["Responsive Design", "Contact Form"],
            "offer_type": offer_type,
        }

    def get_offer_data(self):
        """Return a valid payload for offer creation."""
        return {
            "title": "New Website Design",
            "image": None,
            "description": "Professional website development",
            "details": self.get_offer_details(),
        }
