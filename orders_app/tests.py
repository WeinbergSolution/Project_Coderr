"""Tests for order endpoints."""

from decimal import Decimal

from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework import status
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


class OrderListTests(OrderTestBase):
    """Test order listing, authentication and response structure."""

    def test_customer_can_list_orders(self):
        """Ensure customers can retrieve their own orders."""
        self.authenticate(self.customer)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], self.order.pk)

    def test_business_can_list_orders(self):
        """Ensure businesses can retrieve assigned orders."""
        self.authenticate(self.business)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], self.order.pk)

    def test_unauthenticated_user_cannot_list_orders(self):
        """Reject order listing without authentication."""
        response = self.client.get(self.list_url)
        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_customer_cannot_list_foreign_orders(self):
        """Exclude orders belonging to other customers."""
        self.create_order(self.other_customer, self.business)
        self.authenticate(self.customer)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], self.order.pk)

    def test_business_cannot_list_foreign_orders(self):
        """Exclude orders assigned to other business users."""
        self.create_order(self.customer, self.other_business)
        self.authenticate(self.business)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], self.order.pk)

    def test_customer_without_orders_receives_empty_list(self):
        """Return an empty list for customers without orders."""
        self.authenticate(self.other_customer)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_business_without_orders_receives_empty_list(self):
        """Return an empty list for businesses without orders."""
        self.authenticate(self.other_business)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_order_response_fields(self):
        """Ensure the response contains exactly the required fields."""
        self.authenticate(self.customer)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        expected_fields = {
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
        }
        self.assertEqual(set(response.data[0]), expected_fields)

    def test_order_response_values(self):
        """Ensure serialized order values match stored package data."""
        self.authenticate(self.customer)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data[0]
        self.assertEqual(data["customer_user"], self.customer.pk)
        self.assertEqual(data["business_user"], self.business.pk)
        self.assertEqual(data["title"], self.order.title)
        self.assertEqual(data["revisions"], self.order.revisions)
        self.assertEqual(data["features"], self.order.features)
        self.assertEqual(data["offer_type"], self.order.offer_type)
        self.assertEqual(data["status"], self.order.status)

    def test_order_price_is_numeric(self):
        """Ensure the rendered order price is a JSON number."""
        self.authenticate(self.customer)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        price = response.json()[0]["price"]
        self.assertIsInstance(price, (int, float))
        self.assertEqual(price, float(self.order.price))

    def test_orders_are_not_paginated(self):
        """Ensure orders are returned as an unpaginated list."""
        self.authenticate(self.customer)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsInstance(response.data, list)

    def test_orders_are_sorted_by_creation_date(self):
        """Ensure newer orders appear before older orders."""
        newer_order = self.create_order(self.customer, self.business)
        self.authenticate(self.customer)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        order_ids = [order["id"] for order in response.data]
        self.assertEqual(order_ids, [newer_order.pk, self.order.pk])

    def test_orders_include_all_statuses(self):
        """Ensure order listing includes every supported status."""
        self.create_order(self.customer, self.business, Order.Status.COMPLETED)
        self.create_order(self.customer, self.business, Order.Status.CANCELLED)
        self.authenticate(self.customer)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        statuses = {order["status"] for order in response.data}
        self.assertEqual(statuses, set(Order.Status.values))

    def test_order_delivery_time_and_timestamps(self):
        """Ensure delivery time and timestamps are serialized."""
        self.authenticate(self.customer)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data[0]
        self.assertEqual(
            data["delivery_time_in_days"],
            self.order.delivery_time_in_days,
        )
        self.assertIsNotNone(data["created_at"])
        self.assertIsNotNone(data["updated_at"])
