"""Tests for offer and offer detail endpoints."""

from decimal import Decimal

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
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
                self.assertEqual(
                    detail["url"], f"/offerdetails/{detail['id']}/"
                )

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


class OfferFilterTests(OfferTestBase):
    """Test offer filtering, searching and ordering."""

    def setUp(self):
        """Create additional offers with different package values."""
        super().setUp()
        self.other_offer = self.create_offer(
            self.other_business, "Logo Design"
        )
        self.other_offer.details.update(
            price=Decimal("50.00"),
            delivery_time_in_days=3,
        )
        self.other_offer.description = "Professional logo creation"
        self.other_offer.save()

    def test_filter_by_creator(self):
        """Ensure that offers can be filtered by their creator."""
        response = self.client.get(
            self.list_url, {"creator_id": self.business.pk}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], self.offer.pk)

    def test_filter_by_minimum_price(self):
        """Ensure that offers below the minimum price are excluded."""
        response = self.client.get(self.list_url, {"min_price": 100})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], self.offer.pk)

    def test_filter_by_maximum_delivery_time(self):
        """Ensure that offers exceeding the delivery time are excluded."""
        response = self.client.get(self.list_url, {"max_delivery_time": 3})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(
            response.data["results"][0]["id"], self.other_offer.pk
        )

    def test_combined_filters(self):
        """Ensure that multiple offer filters can be combined."""
        params = {
            "creator_id": self.business.pk,
            "min_price": 100,
            "max_delivery_time": 7,
        }
        response = self.client.get(self.list_url, params)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], self.offer.pk)

    def test_filter_without_matches(self):
        """Ensure that unmatched filters return an empty result."""
        response = self.client.get(self.list_url, {"min_price": 1000})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 0)
        self.assertEqual(response.data["results"], [])

    def test_search_by_title(self):
        """Ensure that offers can be searched by title."""
        response = self.client.get(self.list_url, {"search": "Website"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], self.offer.pk)

    def test_search_by_description(self):
        """Ensure that offers can be searched by description."""
        response = self.client.get(self.list_url, {"search": "logo creation"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(
            response.data["results"][0]["id"], self.other_offer.pk
        )

    def test_case_insensitive_search(self):
        """Ensure that offer searches are case insensitive."""
        response = self.client.get(self.list_url, {"search": "WEBSITE"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)

    def test_order_by_price_ascending(self):
        """Ensure that offers can be ordered by ascending price."""
        response = self.client.get(self.list_url, {"ordering": "min_price"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        prices = [offer["min_price"] for offer in response.data["results"]]
        self.assertEqual(prices, [Decimal("50"), Decimal("100")])

    def test_order_by_price_descending(self):
        """Ensure that offers can be ordered by descending price."""
        response = self.client.get(self.list_url, {"ordering": "-min_price"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        prices = [offer["min_price"] for offer in response.data["results"]]
        self.assertEqual(prices, [Decimal("100"), Decimal("50")])

    def test_order_by_updated_at_ascending(self):
        """Ensure that older offers can be returned first."""
        response = self.client.get(self.list_url, {"ordering": "updated_at"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["results"][0]["id"], self.offer.pk)

    def test_order_by_updated_at_descending(self):
        """Ensure that recently updated offers can be returned first."""
        response = self.client.get(self.list_url, {"ordering": "-updated_at"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["results"][0]["id"], self.other_offer.pk
        )

    def test_invalid_creator_id(self):
        """Reject invalid creator ID filter values."""
        for value in ("abc", "1.5", "-1", "0"):
            with self.subTest(value=value):
                response = self.client.get(
                    self.list_url, {"creator_id": value}
                )
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )

    def test_invalid_minimum_price(self):
        """Reject invalid minimum price filter values."""
        for value in ("abc", "-1"):
            with self.subTest(value=value):
                response = self.client.get(self.list_url, {"min_price": value})
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )

    def test_invalid_maximum_delivery_time(self):
        """Reject invalid maximum delivery time filter values."""
        for value in ("abc", "2.5", "-1"):
            with self.subTest(value=value):
                response = self.client.get(
                    self.list_url, {"max_delivery_time": value}
                )
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )


class OfferPaginationTests(OfferTestBase):
    """Test offer pagination and page size validation."""

    def setUp(self):
        """Create enough offers to test multiple result pages."""
        super().setUp()
        for index in range(7):
            self.create_offer(self.business, f"Test Offer {index}")

    def test_default_page_size(self):
        """Ensure that six offers are returned by default."""
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 8)
        self.assertEqual(len(response.data["results"]), 6)

    def test_custom_page_size(self):
        """Ensure that a custom page size is supported."""
        response = self.client.get(self.list_url, {"page_size": 3})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 8)
        self.assertEqual(len(response.data["results"]), 3)

    def test_first_page_navigation(self):
        """Ensure that the first page contains a next page link."""
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(response.data["next"])
        self.assertIsNone(response.data["previous"])

    def test_last_page_navigation(self):
        """Ensure that the last page contains a previous page link."""
        response = self.client.get(self.list_url, {"page": 2})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 2)
        self.assertIsNone(response.data["next"])
        self.assertIsNotNone(response.data["previous"])

    def test_pages_contain_different_offers(self):
        """Ensure that consecutive pages contain distinct offers."""
        first = self.client.get(self.list_url)
        second = self.client.get(self.list_url, {"page": 2})
        first_ids = {offer["id"] for offer in first.data["results"]}
        second_ids = {offer["id"] for offer in second.data["results"]}
        self.assertTrue(first_ids.isdisjoint(second_ids))
        self.assertEqual(len(first_ids | second_ids), 8)

    def test_minimum_page_size(self):
        """Ensure that a page size of one is accepted."""
        response = self.client.get(self.list_url, {"page_size": 1})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)

    def test_maximum_page_size(self):
        """Ensure that the maximum allowed page size is accepted."""
        response = self.client.get(self.list_url, {"page_size": 100})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 8)
        self.assertIsNone(response.data["next"])

    def test_invalid_page_size(self):
        """Reject invalid or unsupported page size values."""
        for value in ("abc", "2.5", "0", "-1", "101", ""):
            with self.subTest(value=value):
                response = self.client.get(self.list_url, {"page_size": value})
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )
                self.assertIn("page_size", response.data)

    def test_invalid_page_number(self):
        """Reject invalid or nonexistent page numbers."""
        for value in ("abc", "0", "-1", "99999"):
            with self.subTest(value=value):
                response = self.client.get(self.list_url, {"page": value})
                self.assertEqual(
                    response.status_code, status.HTTP_404_NOT_FOUND
                )

    def test_pagination_preserves_query_parameters(self):
        """Ensure that pagination links preserve query parameters."""
        params = {"page_size": 2, "search": "Test"}
        response = self.client.get(self.list_url, params)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 7)
        self.assertIn("page_size=2", response.data["next"])
        self.assertIn("search=Test", response.data["next"])


class OfferCreateTests(OfferTestBase):
    """Test offer creation and nested package validation."""

    def setUp(self):
        """Authenticate the business user and prepare valid data."""
        super().setUp()
        self.authenticate(self.business)
        self.payload = self.get_offer_data()

    def test_create_offer(self):
        """Ensure that business users can create offers."""
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Offer.objects.count(), 2)

    def test_create_offer_owner(self):
        """Ensure that the authenticated user becomes the owner."""
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        offer = Offer.objects.get(pk=response.data["id"])
        self.assertEqual(offer.user, self.business)

    def test_create_offer_packages(self):
        """Ensure that all three offer packages are created."""
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        offer = Offer.objects.get(pk=response.data["id"])
        self.assertEqual(offer.details.count(), 3)
        self.assertEqual(
            set(offer.details.values_list("offer_type", flat=True)),
            {"basic", "standard", "premium"},
        )

    def test_create_offer_response_fields(self):
        """Ensure that the creation response contains expected fields."""
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        expected = {"id", "title", "image", "description", "details"}
        self.assertEqual(set(response.data), expected)

    def test_create_offer_detail_response_fields(self):
        """Ensure that created packages contain all required fields."""
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        expected = {
            "id",
            "title",
            "revisions",
            "delivery_time_in_days",
            "price",
            "features",
            "offer_type",
        }
        for detail in response.data["details"]:
            self.assertEqual(set(detail), expected)

    def test_create_offer_package_values(self):
        """Ensure that package values are stored correctly."""
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        detail = OfferDetail.objects.get(
            offer_id=response.data["id"], offer_type="basic"
        )
        self.assertEqual(detail.price, Decimal("100.00"))
        self.assertEqual(detail.delivery_time_in_days, 7)
        self.assertEqual(detail.revisions, 3)
        self.assertEqual(
            detail.features, self.payload["details"][0]["features"]
        )

    def test_create_offer_unauthenticated(self):
        """Reject offer creation by unauthenticated users."""
        self.client.credentials()
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(Offer.objects.count(), 1)

    def test_create_offer_as_customer(self):
        """Reject offer creation by customer users."""
        self.authenticate(self.customer)
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Offer.objects.count(), 1)

    def test_create_offer_without_profile(self):
        """Reject offer creation by users without a profile."""
        user = User.objects.create_user(username="no_profile")
        Token.objects.create(user=user)
        self.authenticate(user)
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Offer.objects.count(), 1)

    def test_create_offer_missing_title(self):
        """Reject offers without a required title."""
        self.payload.pop("title")
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("title", response.data)

    def test_create_offer_missing_description(self):
        """Reject offers without a required description."""
        self.payload.pop("description")
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("description", response.data)

    def test_create_offer_missing_details(self):
        """Reject offers without package data."""
        self.payload.pop("details")
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("details", response.data)

    def test_create_offer_empty_details(self):
        """Reject offers containing no packages."""
        self.payload["details"] = []
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("details", response.data)

    def test_create_offer_incomplete_packages(self):
        """Reject offers missing a required package type."""
        self.payload["details"].pop()
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("details", response.data)

    def test_create_offer_duplicate_package_types(self):
        """Reject offers containing duplicate package types."""
        self.payload["details"][1]["offer_type"] = "basic"
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("details", response.data)

    def test_create_offer_invalid_package_type(self):
        """Reject packages containing an unsupported offer type."""
        self.payload["details"][0]["offer_type"] = "invalid"
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_offer_negative_price(self):
        """Reject packages containing negative prices."""
        self.payload["details"][0]["price"] = -100
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_offer_negative_delivery_time(self):
        """Reject packages containing negative delivery times."""
        self.payload["details"][0]["delivery_time_in_days"] = -1
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_offer_invalid_features(self):
        """Reject packages containing invalid feature data."""
        self.payload["details"][0]["features"] = "Invalid features"
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_offer_creates_no_records(self):
        """Ensure that invalid offers do not create database records."""
        self.payload["details"][2]["price"] = -100
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Offer.objects.count(), 1)
        self.assertEqual(OfferDetail.objects.count(), 3)


class OfferRetrieveTests(OfferTestBase):
    """Test the retrieval of individual offers."""

    def setUp(self):
        """Authenticate the customer for offer retrieval."""
        super().setUp()
        self.authenticate(self.customer)

    def test_retrieve_offer(self):
        """Ensure that authenticated users can retrieve an offer."""
        response = self.client.get(self.retrieve_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.offer.pk)
        self.assertEqual(response.data["title"], self.offer.title)

    def test_retrieve_offer_as_owner(self):
        """Ensure that owners can retrieve their own offers."""
        self.authenticate(self.business)
        response = self.client.get(self.retrieve_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_retrieve_offer_as_other_business(self):
        """Ensure that business users can retrieve other offers."""
        self.authenticate(self.other_business)
        response = self.client.get(self.retrieve_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_retrieve_offer_unauthenticated(self):
        """Reject offer retrieval by unauthenticated users."""
        self.client.credentials()
        response = self.client.get(self.retrieve_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_retrieve_nonexistent_offer(self):
        """Return a not found response for nonexistent offers."""
        url = reverse("offer-retrieve", args=[99999])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_retrieve_offer_response_fields(self):
        """Ensure that the response contains all required fields."""
        response = self.client.get(self.retrieve_url)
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
        }
        self.assertEqual(set(response.data), expected)

    def test_retrieve_offer_owner_id(self):
        """Ensure that the correct offer owner ID is returned."""
        response = self.client.get(self.retrieve_url)
        self.assertEqual(response.data["user"], self.business.pk)

    def test_retrieve_offer_minimum_price(self):
        """Ensure that the lowest package price is returned."""
        response = self.client.get(self.retrieve_url)
        self.assertEqual(response.data["min_price"], Decimal("100.00"))

    def test_retrieve_offer_minimum_delivery_time(self):
        """Ensure that the shortest delivery time is returned."""
        response = self.client.get(self.retrieve_url)
        self.assertEqual(response.data["min_delivery_time"], 7)

    def test_retrieve_offer_absolute_detail_urls(self):
        """Ensure that package references contain absolute URLs."""
        response = self.client.get(self.retrieve_url)
        details = response.data["details"]
        self.assertEqual(len(details), 3)
        for detail in details:
            path = reverse("offer-detail", args=[detail["id"]])
            self.assertEqual(set(detail), {"id", "url"})
            self.assertEqual(detail["url"], f"http://testserver{path}")

    def test_retrieve_offer_detail_ids(self):
        """Ensure that all associated package IDs are returned."""
        response = self.client.get(self.retrieve_url)
        expected = set(self.offer.details.values_list("id", flat=True))
        actual = {detail["id"] for detail in response.data["details"]}
        self.assertEqual(actual, expected)

    def test_retrieve_offer_without_image(self):
        """Ensure that offers without images return a null value."""
        response = self.client.get(self.retrieve_url)
        self.assertIsNone(response.data["image"])

    def test_retrieve_offer_ignores_list_filters(self):
        """Ensure that list filters do not affect offer retrieval."""
        params = {"min_price": 99999, "search": "nonexistent"}
        response = self.client.get(self.retrieve_url, params)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.offer.pk)


class OfferUpdateTests(OfferTestBase):
    """Test partial offer updates and ownership permissions."""

    def setUp(self):
        """Authenticate the offer owner and prepare package data."""
        super().setUp()
        self.authenticate(self.business)
        self.basic_detail = self.offer.details.get(offer_type="basic")

    def patch_offer(self, payload):
        """Send a partial update request to the offer endpoint."""
        return self.client.patch(self.retrieve_url, payload, format="json")

    def test_update_offer_title(self):
        """Ensure that the offer title can be updated."""
        response = self.patch_offer({"title": "Updated Website"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.title, "Updated Website")

    def test_update_offer_description(self):
        """Ensure that the offer description can be updated."""
        response = self.patch_offer({"description": "New description"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.description, "New description")

    def test_update_preserves_unspecified_fields(self):
        """Ensure that omitted offer fields remain unchanged."""
        description = self.offer.description
        response = self.patch_offer({"title": "Updated Title"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.description, description)
        self.assertEqual(self.offer.user, self.business)
        self.assertEqual(self.offer.details.count(), 3)

    def test_update_offer_package(self):
        """Ensure that an individual package can be updated."""
        detail = self.get_package_data("basic", 150, 5)
        response = self.patch_offer({"details": [detail]})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.basic_detail.refresh_from_db()
        self.assertEqual(self.basic_detail.price, Decimal("150.00"))
        self.assertEqual(self.basic_detail.delivery_time_in_days, 5)

    def test_partial_package_update(self):
        """Ensure that individual package fields can be updated."""
        detail = {"offer_type": "basic", "price": 175}
        response = self.patch_offer({"details": [detail]})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.basic_detail.refresh_from_db()
        self.assertEqual(self.basic_detail.price, Decimal("175.00"))
        self.assertEqual(self.basic_detail.delivery_time_in_days, 7)

    def test_update_preserves_package_ids(self):
        """Ensure that updating packages preserves their identities."""
        expected = set(self.offer.details.values_list("id", flat=True))
        detail = self.get_package_data("basic", 150, 5)
        response = self.patch_offer({"details": [detail]})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        actual = set(self.offer.details.values_list("id", flat=True))
        self.assertEqual(actual, expected)

    def test_update_preserves_other_packages(self):
        """Ensure that unspecified packages remain unchanged."""
        detail = {"offer_type": "basic", "price": 150}
        response = self.patch_offer({"details": [detail]})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        standard = self.offer.details.get(offer_type="standard")
        premium = self.offer.details.get(offer_type="premium")
        self.assertEqual(standard.price, Decimal("200.00"))
        self.assertEqual(premium.price, Decimal("350.00"))

    def test_update_response_fields(self):
        """Ensure that the update response contains expected fields."""
        response = self.patch_offer({"title": "Updated Title"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        expected = {"id", "title", "image", "description", "details"}
        self.assertEqual(set(response.data), expected)
        self.assertEqual(len(response.data["details"]), 3)

    def test_update_response_contains_updated_package(self):
        """Ensure that the response contains updated package values."""
        detail = {"offer_type": "basic", "price": 150}
        response = self.patch_offer({"details": [detail]})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        packages = {
            item["offer_type"]: item for item in response.data["details"]
        }
        self.assertEqual(packages["basic"]["price"], Decimal("150.00"))

    def test_update_recalculates_minimum_price(self):
        """Ensure that retrieval returns the updated minimum price."""
        detail = {"offer_type": "basic", "price": 150}
        response = self.patch_offer({"details": [detail]})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.client.get(self.retrieve_url)
        self.assertEqual(response.data["min_price"], Decimal("150.00"))

    def test_update_offer_unauthenticated(self):
        """Reject offer updates by unauthenticated users."""
        self.client.credentials()
        response = self.patch_offer({"title": "Unauthorized Update"})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_update_offer_as_customer(self):
        """Reject offer updates by customer users."""
        self.authenticate(self.customer)
        response = self.patch_offer({"title": "Unauthorized Update"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_update_offer_as_other_business(self):
        """Reject offer updates by another business user."""
        self.authenticate(self.other_business)
        response = self.patch_offer({"title": "Unauthorized Update"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.title, "Website Design")

    def test_update_nonexistent_offer(self):
        """Return a not found response for nonexistent offers."""
        self.retrieve_url = reverse("offer-retrieve", args=[99999])
        response = self.patch_offer({"title": "Updated Title"})
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_update_offer_empty_title(self):
        """Reject updates containing an empty offer title."""
        response = self.patch_offer({"title": ""})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("title", response.data)

    def test_update_package_missing_type(self):
        """Reject package updates without an identifying offer type."""
        response = self.patch_offer({"details": [{"price": 150}]})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("details", response.data)

    def test_update_duplicate_package_types(self):
        """Reject updates containing duplicate package types."""
        details = [
            {"offer_type": "basic", "price": 150},
            {"offer_type": "basic", "price": 200},
        ]
        response = self.patch_offer({"details": details})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_update_package_invalid_type(self):
        """Reject updates containing unsupported package types."""
        detail = {"offer_type": "invalid", "price": 150}
        response = self.patch_offer({"details": [detail]})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_update_package_negative_price(self):
        """Reject package updates containing negative prices."""
        detail = {"offer_type": "basic", "price": -100}
        response = self.patch_offer({"details": [detail]})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_update_nonexistent_package(self):
        """Reject updates targeting a missing offer package."""
        self.basic_detail.delete()
        detail = {"offer_type": "basic", "price": 150}
        response = self.patch_offer({"details": [detail]})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.offer.details.count(), 2)

    def test_update_transaction_rollback(self):
        """Ensure that failed package updates roll back all changes."""
        self.offer.details.filter(offer_type="premium").delete()
        details = [
            {"offer_type": "basic", "price": 150},
            {"offer_type": "premium", "price": 500},
        ]
        payload = {"title": "Updated Title", "details": details}
        response = self.patch_offer(payload)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.offer.refresh_from_db()
        self.basic_detail.refresh_from_db()
        self.assertEqual(self.offer.title, "Website Design")
        self.assertEqual(self.basic_detail.price, Decimal("100.00"))

    def test_put_method_not_allowed(self):
        """Ensure that full offer replacement is not supported."""
        response = self.client.put(
            self.retrieve_url, self.get_offer_data(), format="json"
        )
        self.assertEqual(
            response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED
        )


class OfferDeleteTests(OfferTestBase):
    """Test offer deletion and ownership permissions."""

    def setUp(self):
        """Authenticate the owner for offer deletion."""
        super().setUp()
        self.authenticate(self.business)

    def test_delete_offer(self):
        """Ensure that owners can delete their offers."""
        response = self.client.delete(self.retrieve_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Offer.objects.filter(pk=self.offer.pk).exists())

    def test_delete_offer_response_body(self):
        """Ensure that successful deletion returns no response body."""
        response = self.client.delete(self.retrieve_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(response.content, b"")

    def test_delete_offer_cascades_to_packages(self):
        """Ensure that associated packages are deleted automatically."""
        detail_ids = list(self.offer.details.values_list("id", flat=True))
        response = self.client.delete(self.retrieve_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(
            OfferDetail.objects.filter(pk__in=detail_ids).exists()
        )

    def test_delete_offer_preserves_other_offers(self):
        """Ensure that unrelated offers and packages remain unchanged."""
        other = self.create_offer(self.other_business)
        response = self.client.delete(self.retrieve_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertTrue(Offer.objects.filter(pk=other.pk).exists())
        self.assertEqual(other.details.count(), 3)

    def test_delete_offer_preserves_owner(self):
        """Ensure that deleting an offer does not delete its owner."""
        response = self.client.delete(self.retrieve_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertTrue(User.objects.filter(pk=self.business.pk).exists())
        self.assertTrue(Profile.objects.filter(user=self.business).exists())

    def test_delete_offer_unauthenticated(self):
        """Reject offer deletion by unauthenticated users."""
        self.client.credentials()
        response = self.client.delete(self.retrieve_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(Offer.objects.count(), 1)
        self.assertEqual(OfferDetail.objects.count(), 3)

    def test_delete_offer_as_customer(self):
        """Reject offer deletion by customer users."""
        self.authenticate(self.customer)
        response = self.client.delete(self.retrieve_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Offer.objects.count(), 1)
        self.assertEqual(OfferDetail.objects.count(), 3)

    def test_delete_offer_as_other_business(self):
        """Reject offer deletion by another business user."""
        self.authenticate(self.other_business)
        response = self.client.delete(self.retrieve_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Offer.objects.count(), 1)
        self.assertEqual(OfferDetail.objects.count(), 3)

    def test_delete_nonexistent_offer(self):
        """Return a not found response for nonexistent offers."""
        url = reverse("offer-retrieve", args=[99999])
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_delete_offer_twice(self):
        """Ensure that deleting an already deleted offer returns 404."""
        first = self.client.delete(self.retrieve_url)
        second = self.client.delete(self.retrieve_url)
        self.assertEqual(first.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(second.status_code, status.HTTP_404_NOT_FOUND)

    def test_deleted_offer_not_in_list(self):
        """Ensure that deleted offers disappear from the public list."""
        response = self.client.delete(self.retrieve_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 0)
        self.assertEqual(response.data["results"], [])


class OfferDetailTests(OfferTestBase):
    """Test the retrieval of individual offer packages."""

    def setUp(self):
        """Authenticate the customer and prepare a package URL."""
        super().setUp()
        self.authenticate(self.customer)
        self.detail = self.offer.details.get(offer_type="basic")
        self.detail_url = reverse("offer-detail", args=[self.detail.pk])

    def test_retrieve_offer_detail(self):
        """Ensure that authenticated users can retrieve packages."""
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.detail.pk)

    def test_retrieve_offer_detail_as_owner(self):
        """Ensure that owners can retrieve their own packages."""
        self.authenticate(self.business)
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_retrieve_offer_detail_as_other_business(self):
        """Ensure that other business users can retrieve packages."""
        self.authenticate(self.other_business)
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_retrieve_offer_detail_unauthenticated(self):
        """Reject package retrieval by unauthenticated users."""
        self.client.credentials()
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_retrieve_nonexistent_offer_detail(self):
        """Return a not found response for nonexistent packages."""
        url = reverse("offer-detail", args=[99999])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_offer_detail_response_fields(self):
        """Ensure that packages contain all required response fields."""
        response = self.client.get(self.detail_url)
        expected = {
            "id",
            "title",
            "revisions",
            "delivery_time_in_days",
            "price",
            "features",
            "offer_type",
        }
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(set(response.data), expected)

    def test_offer_detail_response_values(self):
        """Ensure that the response contains the stored package data."""
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], self.detail.title)
        self.assertEqual(response.data["revisions"], 3)
        self.assertEqual(response.data["delivery_time_in_days"], 7)
        self.assertEqual(response.data["price"], Decimal("100.00"))
        self.assertEqual(response.data["features"], self.detail.features)
        self.assertEqual(response.data["offer_type"], "basic")

    def test_offer_detail_price_is_numeric(self):
        """Ensure that the rendered JSON price is numeric."""
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        price = response.json()["price"]
        self.assertIsInstance(price, (int, float))
        self.assertEqual(price, 100)

    def test_retrieve_all_package_types(self):
        """Ensure that all available package types can be retrieved."""
        for detail in self.offer.details.all():
            with self.subTest(offer_type=detail.offer_type):
                url = reverse("offer-detail", args=[detail.pk])
                response = self.client.get(url)
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual(
                    response.data["offer_type"], detail.offer_type
                )

    def test_offer_detail_ignores_list_filters(self):
        """Ensure that list filters do not affect package retrieval."""
        params = {"min_price": 99999, "search": "nonexistent"}
        response = self.client.get(self.detail_url, params)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.detail.pk)

    def test_offer_detail_write_methods_not_allowed(self):
        """Ensure that individual packages cannot be modified directly."""
        for method in ("post", "put", "patch", "delete"):
            with self.subTest(method=method):
                request = getattr(self.client, method)
                response = request(self.detail_url)
                self.assertEqual(
                    response.status_code,
                    status.HTTP_405_METHOD_NOT_ALLOWED,
                )

    def test_retrieve_deleted_offer_detail(self):
        """Ensure that deleted packages can no longer be retrieved."""
        self.offer.delete()
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class OfferModelTests(OfferTestBase):
    """Test offer models and database constraints."""

    def test_offer_string_representation(self):
        """Ensure that offers have a readable string representation."""
        self.assertEqual(str(self.offer), self.offer.title)

    def test_offer_detail_string_representation(self):
        """Ensure that packages have a readable string representation."""
        detail = self.offer.details.get(offer_type="basic")
        expected = f"{detail.title} ({detail.offer_type})"
        self.assertEqual(str(detail), expected)

    def test_offer_user_relationship(self):
        """Ensure that offers are associated with their creator."""
        self.assertEqual(self.offer.user, self.business)
        self.assertIn(self.offer, self.business.offers.all())

    def test_offer_detail_relationship(self):
        """Ensure that packages belong to their associated offer."""
        detail = self.offer.details.get(offer_type="basic")
        self.assertEqual(detail.offer, self.offer)
        self.assertEqual(self.offer.details.count(), 3)

    def test_offer_default_image(self):
        """Ensure that offers can be created without an image."""
        self.assertFalse(self.offer.image)

    def test_offer_timestamps(self):
        """Ensure that offer timestamps are populated automatically."""
        self.assertIsNotNone(self.offer.created_at)
        self.assertIsNotNone(self.offer.updated_at)
        self.assertGreaterEqual(self.offer.updated_at, self.offer.created_at)

    def test_unique_offer_package_type(self):
        """Prevent duplicate package types within the same offer."""
        data = self.get_package_data("basic", 150, 5)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                OfferDetail.objects.create(offer=self.offer, **data)
        self.assertEqual(self.offer.details.count(), 3)

    def test_same_package_type_for_different_offers(self):
        """Allow identical package types across different offers."""
        other = self.create_offer(self.other_business)
        self.assertTrue(other.details.filter(offer_type="basic").exists())
        self.assertEqual(
            OfferDetail.objects.filter(offer_type="basic").count(), 2
        )

    def test_delete_user_cascades_to_offers(self):
        """Ensure that deleting a creator removes associated offers."""
        offer_id = self.offer.pk
        self.business.delete()
        self.assertFalse(Offer.objects.filter(pk=offer_id).exists())
        self.assertFalse(
            OfferDetail.objects.filter(offer_id=offer_id).exists()
        )

    def test_offer_type_choices(self):
        """Ensure that all required package types are available."""
        self.assertEqual(
            set(OfferDetail.OfferType.values),
            {"basic", "standard", "premium"},
        )
