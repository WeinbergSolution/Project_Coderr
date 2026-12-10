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


class OfferListTests(OfferTestBase):
    """Test the public offer list endpoint."""

    def test_public_offer_list(self):
        """Ensure that unauthenticated users can retrieve offers."""
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)

    def test_authenticated_offer_list(self):
        """Ensure that authenticated users can retrieve offers."""
        self.authenticate(self.customer)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)

    def test_paginated_response_fields(self):
        """Ensure that the response contains all pagination fields."""
        response = self.client.get(self.list_url)
        expected = {"count", "next", "previous", "results"}
        self.assertEqual(set(response.data), expected)

    def test_offer_response_fields(self):
        """Ensure that offers contain the expected response fields."""
        response = self.client.get(self.list_url)
        expected = {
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
        }
        self.assertEqual(set(response.data["results"][0]), expected)

    def test_offer_minimum_price(self):
        """Ensure that the lowest package price is returned."""
        response = self.client.get(self.list_url)
        offer = response.data["results"][0]
        self.assertEqual(offer["min_price"], Decimal("100.00"))

    def test_offer_minimum_delivery_time(self):
        """Ensure that the shortest package delivery time is returned."""
        response = self.client.get(self.list_url)
        offer = response.data["results"][0]
        self.assertEqual(offer["min_delivery_time"], 7)

    def test_offer_user_details(self):
        """Ensure that public creator information is returned."""
        response = self.client.get(self.list_url)
        user_details = response.data["results"][0]["user_details"]
        expected = {
            "first_name": self.business.first_name,
            "last_name": self.business.last_name,
            "username": self.business.username,
        }
        self.assertEqual(user_details, expected)

    def test_offer_detail_links(self):
        """Ensure that all package references contain relative URLs."""
        response = self.client.get(self.list_url)
        details = response.data["results"][0]["details"]
        self.assertEqual(len(details), 3)
        for detail in details:
            with self.subTest(detail=detail):
                self.assertEqual(set(detail), {"id", "url"})
                self.assertEqual(detail["url"], f"/offerdetails/{detail['id']}/")

    def test_empty_offer_list(self):
        """Ensure that an empty database returns an empty offer list."""
        Offer.objects.all().delete()
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 0)
        self.assertEqual(response.data["results"], [])

    def test_multiple_offers(self):
        """Ensure that offers from different creators are returned."""
        self.create_offer(self.other_business, "Logo Design")
        response = self.client.get(self.list_url)
        self.assertEqual(response.data["count"], 2)
        self.assertEqual(len(response.data["results"]), 2)

    def test_default_ordering(self):
        """Ensure that recently updated offers are returned first."""
        latest = self.create_offer(self.other_business, "Logo Design")
        response = self.client.get(self.list_url)
        self.assertEqual(response.data["results"][0]["id"], latest.pk)
