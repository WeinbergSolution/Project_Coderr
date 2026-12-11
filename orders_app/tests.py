"""Tests for order endpoints."""

from decimal import Decimal

from django.contrib.auth.models import AnonymousUser, User
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIRequestFactory, APITestCase

from auth_app.models import Profile
from offers_app.models import Offer, OfferDetail
from orders_app.api.permissions import IsBusinessUser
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

    def create_order(
        self, customer, business, order_status=Order.Status.IN_PROGRESS
    ):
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


class OrderCreateTests(OrderTestBase):
    """Test order creation, permissions and package validation."""

    def test_customer_can_create_order(self):
        """Ensure customers can create orders from offer packages."""
        self.authenticate(self.customer)
        response = self.client.post(
            self.list_url,
            {"offer_detail_id": self.detail.pk},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Order.objects.count(), 2)

    def test_business_cannot_create_order(self):
        """Reject order creation by business users."""
        self.authenticate(self.business)
        response = self.client.post(
            self.list_url,
            {"offer_detail_id": self.detail.pk},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Order.objects.count(), 1)

    def test_unauthenticated_user_cannot_create_order(self):
        """Reject order creation without authentication."""
        response = self.client.post(
            self.list_url,
            {"offer_detail_id": self.detail.pk},
            format="json",
        )
        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(Order.objects.count(), 1)

    def test_user_without_profile_cannot_create_order(self):
        """Reject order creation by users without profiles."""
        user = User.objects.create_user(username="no_profile")
        Token.objects.create(user=user)
        self.authenticate(user)
        response = self.client.post(
            self.list_url,
            {"offer_detail_id": self.detail.pk},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_missing_offer_detail_id(self):
        """Reject requests without an offer package identifier."""
        self.authenticate(self.customer)
        response = self.client.post(self.list_url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("offer_detail_id", response.data)

    def test_invalid_offer_detail_id(self):
        """Reject nonnumeric offer package identifiers."""
        self.authenticate(self.customer)
        response = self.client.post(
            self.list_url,
            {"offer_detail_id": "invalid"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_negative_offer_detail_id(self):
        """Reject negative offer package identifiers."""
        self.authenticate(self.customer)
        response = self.client.post(
            self.list_url,
            {"offer_detail_id": -1},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_zero_offer_detail_id(self):
        """Reject zero as an offer package identifier."""
        self.authenticate(self.customer)
        response = self.client.post(
            self.list_url,
            {"offer_detail_id": 0},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_null_offer_detail_id(self):
        """Reject null offer package identifiers."""
        self.authenticate(self.customer)
        response = self.client.post(
            self.list_url,
            {"offer_detail_id": None},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_nonexistent_offer_detail_id(self):
        """Return not found for nonexistent offer packages."""
        self.authenticate(self.customer)
        response = self.client.post(
            self.list_url,
            {"offer_detail_id": 999999},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(Order.objects.count(), 1)

    def create_order_request(self):
        """Submit an authenticated order creation request."""
        self.authenticate(self.customer)
        return self.client.post(
            self.list_url,
            {"offer_detail_id": self.detail.pk},
            format="json",
        )

    def test_order_customer_is_authenticated_user(self):
        """Assign the authenticated customer to the created order."""
        response = self.create_order_request()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(pk=response.data["id"])
        self.assertEqual(order.customer_user, self.customer)

    def test_order_business_is_offer_owner(self):
        """Assign the offer owner as the business user."""
        response = self.create_order_request()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(pk=response.data["id"])
        self.assertEqual(order.business_user, self.business)

    def test_order_initial_status(self):
        """Ensure newly created orders are initially in progress."""
        response = self.create_order_request()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(pk=response.data["id"])
        self.assertEqual(order.status, Order.Status.IN_PROGRESS)

    def test_order_copies_package_data(self):
        """Ensure all package fields are copied into the order."""
        response = self.create_order_request()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(pk=response.data["id"])
        for field, value in self.get_package_data().items():
            with self.subTest(field=field):
                self.assertEqual(getattr(order, field), value)

    def test_order_response_fields(self):
        """Ensure order creation returns the complete order data."""
        response = self.create_order_request()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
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
        self.assertEqual(set(response.data), expected_fields)

    def test_order_response_price_is_numeric(self):
        """Ensure the created order price is a JSON number."""
        response = self.create_order_request()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        price = response.json()["price"]
        self.assertIsInstance(price, (int, float))
        self.assertEqual(price, float(self.detail.price))

    def test_order_survives_package_update(self):
        """Preserve order data when the original package changes."""
        response = self.create_order_request()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(pk=response.data["id"])
        self.detail.title = "Updated Package"
        self.detail.price = Decimal("250.00")
        self.detail.save()
        order.refresh_from_db()
        self.assertEqual(order.title, "Basic Package")
        self.assertEqual(order.price, Decimal("100.00"))

    def test_order_survives_offer_deletion(self):
        """Preserve existing orders when their offer is deleted."""
        response = self.create_order_request()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        order_id = response.data["id"]
        self.offer.delete()
        self.assertTrue(Order.objects.filter(pk=order_id).exists())

    def test_customer_can_order_same_package_multiple_times(self):
        """Allow customers to purchase the same package repeatedly."""
        first_response = self.create_order_request()
        second_response = self.create_order_request()
        self.assertEqual(first_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second_response.status_code, status.HTTP_201_CREATED)
        self.assertNotEqual(
            first_response.data["id"],
            second_response.data["id"],
        )
        self.assertEqual(Order.objects.count(), 3)

    def test_customer_cannot_manipulate_order_price(self):
        """Ignore client-supplied prices during order creation."""
        self.authenticate(self.customer)
        response = self.client.post(
            self.list_url,
            {"offer_detail_id": self.detail.pk, "price": 1},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(pk=response.data["id"])
        self.assertEqual(order.price, self.detail.price)

    def test_customer_cannot_manipulate_order_status(self):
        """Ignore client-supplied statuses during order creation."""
        self.authenticate(self.customer)
        response = self.client.post(
            self.list_url,
            {"offer_detail_id": self.detail.pk, "status": "completed"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(pk=response.data["id"])
        self.assertEqual(order.status, Order.Status.IN_PROGRESS)

    def test_customer_cannot_manipulate_order_participants(self):
        """Prevent clients from assigning different order participants."""
        self.authenticate(self.customer)
        payload = {
            "offer_detail_id": self.detail.pk,
            "customer_user": self.other_customer.pk,
            "business_user": self.other_business.pk,
        }
        response = self.client.post(self.list_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(pk=response.data["id"])
        self.assertEqual(order.customer_user, self.customer)
        self.assertEqual(order.business_user, self.business)


class OrderUpdateTests(OrderTestBase):
    """Test order status updates, permissions and validation."""

    def update_order_status(self, order_status):
        """Submit an authenticated order status update."""
        self.authenticate(self.business)
        return self.client.patch(
            self.update_url,
            {"status": order_status},
            format="json",
        )

    def test_business_can_complete_order(self):
        """Allow assigned businesses to complete orders."""
        response = self.update_order_status(Order.Status.COMPLETED)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.COMPLETED)

    def test_business_can_cancel_order(self):
        """Allow assigned businesses to cancel orders."""
        response = self.update_order_status(Order.Status.CANCELLED)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.CANCELLED)

    def test_business_can_restore_order_status(self):
        """Allow businesses to restore the in-progress status."""
        self.order.status = Order.Status.COMPLETED
        self.order.save()
        response = self.update_order_status(Order.Status.IN_PROGRESS)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.IN_PROGRESS)

    def test_customer_cannot_update_order(self):
        """Reject order status updates by customers."""
        self.authenticate(self.customer)
        response = self.client.patch(
            self.update_url,
            {"status": "completed"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.IN_PROGRESS)

    def test_other_business_cannot_update_order(self):
        """Reject updates by businesses not assigned to the order."""
        self.authenticate(self.other_business)
        response = self.client.patch(
            self.update_url,
            {"status": "completed"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.IN_PROGRESS)

    def test_unauthenticated_user_cannot_update_order(self):
        """Reject order updates without authentication."""
        response = self.client.patch(
            self.update_url,
            {"status": "completed"},
            format="json",
        )
        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_user_without_profile_cannot_update_order(self):
        """Reject order updates by users without profiles."""
        user = User.objects.create_user(username="no_profile")
        Token.objects.create(user=user)
        self.authenticate(user)
        response = self.client.patch(
            self.update_url,
            {"status": "completed"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_nonexistent_order_returns_not_found(self):
        """Return not found when the requested order does not exist."""
        self.authenticate(self.business)
        url = reverse("order-update", args=[999999])
        response = self.client.patch(
            url,
            {"status": "completed"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_invalid_order_status(self):
        """Reject unsupported order status values."""
        response = self.update_order_status("invalid")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.IN_PROGRESS)

    def test_empty_order_status(self):
        """Reject empty order status values."""
        response = self.update_order_status("")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_null_order_status(self):
        """Reject null order status values."""
        response = self.update_order_status(None)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_missing_order_status(self):
        """Reject requests without an order status."""
        self.authenticate(self.business)
        response = self.client.patch(self.update_url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", response.data)

    def test_order_price_cannot_be_updated(self):
        """Reject attempts to modify the stored order price."""
        self.authenticate(self.business)
        response = self.client.patch(
            self.update_url,
            {"status": "completed", "price": 1},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.order.refresh_from_db()
        self.assertEqual(self.order.price, Decimal("100.00"))
        self.assertEqual(self.order.status, Order.Status.IN_PROGRESS)

    def test_order_title_cannot_be_updated(self):
        """Reject attempts to modify the stored order title."""
        self.authenticate(self.business)
        response = self.client.patch(
            self.update_url,
            {"status": "completed", "title": "Modified"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.order.refresh_from_db()
        self.assertEqual(self.order.title, "Basic Package")

    def test_order_participants_cannot_be_updated(self):
        """Reject attempts to change order participants."""
        self.authenticate(self.business)
        payload = {
            "status": "completed",
            "customer_user": self.other_customer.pk,
            "business_user": self.other_business.pk,
        }
        response = self.client.patch(self.update_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.order.refresh_from_db()
        self.assertEqual(self.order.customer_user, self.customer)
        self.assertEqual(self.order.business_user, self.business)

    def test_unknown_fields_are_rejected(self):
        """Reject fields that are not part of the update serializer."""
        self.authenticate(self.business)
        response = self.client.patch(
            self.update_url,
            {"status": "completed", "unknown_field": "value"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("unknown_field", response.data)

    def test_update_response_fields(self):
        """Ensure status updates return the complete order data."""
        response = self.update_order_status(Order.Status.COMPLETED)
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
        self.assertEqual(set(response.data), expected_fields)

    def test_update_response_status(self):
        """Ensure the response contains the updated order status."""
        response = self.update_order_status(Order.Status.COMPLETED)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], Order.Status.COMPLETED)
        self.assertEqual(response.data["id"], self.order.pk)

    def test_status_update_preserves_package_data(self):
        """Ensure status updates preserve the original package data."""
        response = self.update_order_status(Order.Status.COMPLETED)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.order.refresh_from_db()
        for field, value in self.get_package_data().items():
            with self.subTest(field=field):
                self.assertEqual(getattr(self.order, field), value)

    def test_status_update_changes_updated_at(self):
        """Ensure status updates refresh the modification timestamp."""
        previous_timestamp = self.order.updated_at
        response = self.update_order_status(Order.Status.COMPLETED)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.order.refresh_from_db()
        self.assertGreater(self.order.updated_at, previous_timestamp)

    def test_status_update_preserves_created_at(self):
        """Ensure status updates preserve the creation timestamp."""
        previous_timestamp = self.order.created_at
        response = self.update_order_status(Order.Status.COMPLETED)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.order.refresh_from_db()
        self.assertEqual(self.order.created_at, previous_timestamp)

    def test_put_method_is_not_allowed(self):
        """Reject full order replacement requests."""
        self.authenticate(self.business)
        response = self.client.put(
            self.update_url,
            {"status": "completed"},
            format="json",
        )
        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def test_delete_method_is_not_allowed(self):
        """Reject order deletion requests."""
        self.authenticate(self.business)
        response = self.client.delete(self.update_url)
        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertTrue(Order.objects.filter(pk=self.order.pk).exists())

    def test_get_method_is_not_allowed(self):
        """Reject individual order retrieval requests."""
        self.authenticate(self.business)
        response = self.client.get(self.update_url)
        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class OrderCountTests(OrderTestBase):
    """Test active order counts, authentication and profile validation."""

    def test_customer_can_retrieve_order_count(self):
        """Allow authenticated customers to retrieve order counts."""
        self.authenticate(self.customer)
        response = self.client.get(self.count_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"order_count": 1})

    def test_business_can_retrieve_order_count(self):
        """Allow businesses to retrieve their own order counts."""
        self.authenticate(self.business)
        response = self.client.get(self.count_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"order_count": 1})

    def test_other_business_can_retrieve_order_count(self):
        """Allow businesses to retrieve other business order counts."""
        self.authenticate(self.other_business)
        response = self.client.get(self.count_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"order_count": 1})

    def test_unauthenticated_user_cannot_retrieve_count(self):
        """Reject order count requests without authentication."""
        response = self.client.get(self.count_url)
        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_multiple_active_orders_are_counted(self):
        """Count all active orders assigned to the business."""
        self.create_order(self.customer, self.business)
        self.create_order(self.other_customer, self.business)
        self.authenticate(self.customer)
        response = self.client.get(self.count_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"order_count": 3})

    def test_completed_orders_are_not_counted(self):
        """Exclude completed orders from the active order count."""
        self.create_order(self.customer, self.business, Order.Status.COMPLETED)
        self.authenticate(self.customer)
        response = self.client.get(self.count_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"order_count": 1})

    def test_cancelled_orders_are_not_counted(self):
        """Exclude cancelled orders from the active order count."""
        self.create_order(self.customer, self.business, Order.Status.CANCELLED)
        self.authenticate(self.customer)
        response = self.client.get(self.count_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"order_count": 1})

    def test_foreign_business_orders_are_not_counted(self):
        """Exclude orders assigned to other business users."""
        self.create_order(self.customer, self.other_business)
        self.authenticate(self.customer)
        response = self.client.get(self.count_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"order_count": 1})

    def test_business_without_orders_returns_zero(self):
        """Return zero for businesses without any orders."""
        self.authenticate(self.customer)
        url = reverse("order-count", args=[self.other_business.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"order_count": 0})

    def test_business_without_active_orders_returns_zero(self):
        """Return zero when all existing orders are completed."""
        self.order.status = Order.Status.COMPLETED
        self.order.save()
        self.authenticate(self.customer)
        response = self.client.get(self.count_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"order_count": 0})

    def test_nonexistent_business_returns_not_found(self):
        """Return not found for nonexistent business users."""
        self.authenticate(self.customer)
        url = reverse("order-count", args=[999999])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_customer_id_returns_not_found(self):
        """Reject customer identifiers as business identifiers."""
        self.authenticate(self.customer)
        url = reverse("order-count", args=[self.customer.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_user_without_profile_returns_not_found(self):
        """Reject identifiers belonging to users without profiles."""
        user = User.objects.create_user(username="no_profile")
        self.authenticate(self.customer)
        url = reverse("order-count", args=[user.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_order_count_is_integer(self):
        """Ensure the order count is serialized as an integer."""
        self.authenticate(self.customer)
        response = self.client.get(self.count_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsInstance(response.json()["order_count"], int)

    def test_order_count_changes_after_status_update(self):
        """Ensure completed orders are removed from the active count."""
        self.authenticate(self.business)
        response = self.client.patch(
            self.update_url, {"status": "completed"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.client.get(self.count_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"order_count": 0})

    def test_post_method_is_not_allowed(self):
        """Reject POST requests to the order count endpoint."""
        self.authenticate(self.business)
        response = self.client.post(self.count_url, {}, format="json")
        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class CompletedOrderCountTests(OrderTestBase):
    """Test completed order counts and business profile validation."""

    def test_customer_can_retrieve_completed_count(self):
        """Allow customers to retrieve completed order counts."""
        self.authenticate(self.customer)
        response = self.client.get(self.completed_count_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"completed_order_count": 0})

    def test_business_can_retrieve_completed_count(self):
        """Allow businesses to retrieve their completed order counts."""
        self.authenticate(self.business)
        response = self.client.get(self.completed_count_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"completed_order_count": 0})

    def test_other_business_can_retrieve_completed_count(self):
        """Allow businesses to retrieve other completed order counts."""
        self.authenticate(self.other_business)
        response = self.client.get(self.completed_count_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"completed_order_count": 0})

    def test_unauthenticated_user_cannot_retrieve_count(self):
        """Reject completed order counts without authentication."""
        response = self.client.get(self.completed_count_url)
        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_completed_order_is_counted(self):
        """Include completed orders in the completed order count."""
        self.create_order(self.customer, self.business, Order.Status.COMPLETED)
        self.authenticate(self.customer)
        response = self.client.get(self.completed_count_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"completed_order_count": 1})

    def test_multiple_completed_orders_are_counted(self):
        """Count completed orders from different customers."""
        self.create_order(self.customer, self.business, Order.Status.COMPLETED)
        self.create_order(
            self.other_customer, self.business, Order.Status.COMPLETED
        )
        self.authenticate(self.customer)
        response = self.client.get(self.completed_count_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"completed_order_count": 2})

    def test_active_orders_are_not_counted(self):
        """Exclude active orders from the completed order count."""
        self.create_order(self.customer, self.business)
        self.authenticate(self.customer)
        response = self.client.get(self.completed_count_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"completed_order_count": 0})

    def test_cancelled_orders_are_not_counted(self):
        """Exclude cancelled orders from the completed order count."""
        self.create_order(self.customer, self.business, Order.Status.CANCELLED)
        self.authenticate(self.customer)
        response = self.client.get(self.completed_count_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"completed_order_count": 0})

    def test_foreign_business_orders_are_not_counted(self):
        """Exclude completed orders assigned to other businesses."""
        self.create_order(
            self.customer, self.other_business, Order.Status.COMPLETED
        )
        self.authenticate(self.customer)
        response = self.client.get(self.completed_count_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"completed_order_count": 0})

    def test_business_without_orders_returns_zero(self):
        """Return zero for businesses without any orders."""
        self.authenticate(self.customer)
        url = reverse("completed-order-count", args=[self.other_business.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"completed_order_count": 0})

    def test_nonexistent_business_returns_not_found(self):
        """Return not found for nonexistent business users."""
        self.authenticate(self.customer)
        url = reverse("completed-order-count", args=[999999])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_customer_id_returns_not_found(self):
        """Reject customer identifiers as business identifiers."""
        self.authenticate(self.customer)
        url = reverse("completed-order-count", args=[self.customer.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_user_without_profile_returns_not_found(self):
        """Reject identifiers belonging to users without profiles."""
        user = User.objects.create_user(username="no_profile")
        self.authenticate(self.customer)
        url = reverse("completed-order-count", args=[user.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_completed_order_count_is_integer(self):
        """Ensure the completed order count is an integer."""
        self.authenticate(self.customer)
        response = self.client.get(self.completed_count_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsInstance(response.json()["completed_order_count"], int)

    def test_completed_count_increases_after_status_update(self):
        """Include newly completed orders in the completed count."""
        self.authenticate(self.business)
        response = self.client.patch(
            self.update_url, {"status": "completed"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.client.get(self.completed_count_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"completed_order_count": 1})

    def test_completed_count_decreases_after_status_update(self):
        """Exclude orders that are no longer completed."""
        self.order.status = Order.Status.COMPLETED
        self.order.save()
        self.authenticate(self.business)
        response = self.client.patch(
            self.update_url, {"status": "in_progress"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.client.get(self.completed_count_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"completed_order_count": 0})

    def test_post_method_is_not_allowed(self):
        """Reject POST requests to the completed count endpoint."""
        self.authenticate(self.business)
        response = self.client.post(
            self.completed_count_url, {}, format="json"
        )
        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class OrderModelTests(OrderTestBase):
    """Test order model defaults, relationships and persistence."""

    def test_order_string_representation(self):
        """Ensure orders have a readable string representation."""
        self.assertEqual(
            str(self.order),
            "Basic Package (in_progress)",
        )

    def test_order_default_status(self):
        """Ensure new orders have the default in-progress status."""
        order = Order.objects.create(
            customer_user=self.customer,
            business_user=self.business,
            **self.get_package_data(),
        )
        self.assertEqual(order.status, Order.Status.IN_PROGRESS)

    def test_order_default_features(self):
        """Ensure orders have an empty feature list by default."""
        package_data = self.get_package_data()
        package_data.pop("features")
        order = Order.objects.create(
            customer_user=self.customer,
            business_user=self.business,
            **package_data,
        )
        self.assertEqual(order.features, [])

    def test_order_customer_relationship(self):
        """Ensure orders reference the correct customer."""
        self.assertEqual(self.order.customer_user, self.customer)
        self.assertEqual(
            self.order.customer_user_id,
            self.customer.pk,
        )

    def test_order_business_relationship(self):
        """Ensure orders reference the correct business user."""
        self.assertEqual(self.order.business_user, self.business)
        self.assertEqual(
            self.order.business_user_id,
            self.business.pk,
        )

    def test_customer_reverse_relationship(self):
        """Ensure customers can access their associated orders."""
        self.assertIn(
            self.order,
            self.customer.customer_orders.all(),
        )

    def test_business_reverse_relationship(self):
        """Ensure businesses can access their assigned orders."""
        self.assertIn(
            self.order,
            self.business.business_orders.all(),
        )

    def test_order_deleted_when_customer_is_deleted(self):
        """Ensure customer deletion cascades to associated orders."""
        order_id = self.order.pk
        self.customer.delete()
        self.assertFalse(Order.objects.filter(pk=order_id).exists())

    def test_order_deleted_when_business_is_deleted(self):
        """Ensure business deletion cascades to assigned orders."""
        order_id = self.order.pk
        self.business.delete()
        self.assertFalse(Order.objects.filter(pk=order_id).exists())

    def test_order_survives_offer_detail_deletion(self):
        """Ensure orders remain independent of deleted packages."""
        order_id = self.order.pk
        self.detail.delete()
        self.assertTrue(Order.objects.filter(pk=order_id).exists())

    def test_order_status_choices(self):
        """Ensure all required order status choices are defined."""
        self.assertEqual(
            set(Order.Status.values),
            {"in_progress", "completed", "cancelled"},
        )

    def test_order_offer_type_choices(self):
        """Ensure order package types match offer package types."""
        field = Order._meta.get_field("offer_type")
        self.assertEqual(
            list(field.choices),
            list(OfferDetail.OfferType.choices),
        )

    def test_order_price_preserves_decimal_precision(self):
        """Ensure order prices retain their decimal precision."""
        self.order.price = Decimal("149.99")
        self.order.save()
        self.order.refresh_from_db()
        self.assertEqual(self.order.price, Decimal("149.99"))

    def test_order_timestamps_are_created_automatically(self):
        """Ensure order timestamps are generated automatically."""
        self.assertIsNotNone(self.order.created_at)
        self.assertIsNotNone(self.order.updated_at)
        self.assertGreaterEqual(
            self.order.updated_at,
            self.order.created_at,
        )


class OrderPermissionTests(APITestCase):
    """Test individual order permission behavior."""

    def test_business_permission_rejects_anonymous_user(self):
        """Ensure business permissions reject anonymous users."""
        request = APIRequestFactory().patch("/api/orders/1/")
        request.user = AnonymousUser()
        permission = IsBusinessUser()
        self.assertFalse(permission.has_permission(request, None))
