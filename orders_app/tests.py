"""Tests for order endpoints."""

from decimal import Decimal

from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from auth_app.models import Profile
from offers_app.models import Offer, OfferDetail
from orders_app.models import Order


class OrderTestBase(APITestCase):
    """Provide shared test data for order endpoint tests."""

    def setUp(self):
        """Initialize users, offers, orders and endpoint URLs."""
        self.business = self.create_user("business", "business")
        self.customer = self.create_user("customer", "customer")
        self.other_business = self.create_user("other_business", "business")
        self.other_customer = self.create_user("other_customer", "customer")
        self.offer = self.create_offer(self.business)
        self.detail = self.create_offer_detail(self.offer)
        self.order = self.create_order(self.customer, self.business)
        self.initialize_urls()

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

    def create_offer(self, user):
        """Create an offer belonging to the specified business user."""
        return Offer.objects.create(
            user=user,
            title="Website Design",
            description="Professional website development",
        )

    def get_package_data(self):
        """Return reusable package data for offers and orders."""
        return {
            "title": "Basic Package",
            "revisions": 3,
            "delivery_time_in_days": 7,
            "price": Decimal("100.00"),
            "features": ["Responsive Design", "Contact Form"],
            "offer_type": OfferDetail.OfferType.BASIC,
        }

    def create_offer_detail(self, offer):
        """Create an individual offer package."""
        return OfferDetail.objects.create(
            offer=offer,
            **self.get_package_data(),
        )

    def create_order(self, customer, business, order_status=Order.Status.IN_PROGRESS):
        """Create an order with independent package data."""
        return Order.objects.create(
            customer_user=customer,
            business_user=business,
            status=order_status,
            **self.get_package_data(),
        )

    def initialize_urls(self):
        """Initialize URLs for all order endpoints."""
        self.list_url = reverse("order-list")
        self.update_url = reverse("order-update", args=[self.order.pk])
        self.count_url = reverse("order-count", args=[self.business.pk])
        self.completed_count_url = reverse(
            "completed-order-count", args=[self.business.pk]
        )
