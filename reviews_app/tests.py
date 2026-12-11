"""Automated tests for review functionality."""

from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from auth_app.models import Profile
from reviews_app.models import Review


class ReviewTestBase(APITestCase):
    """Provide shared test data for review tests."""

    def setUp(self):
        """Create users, profiles, tokens, and an initial review."""
        self.business = self.create_user("business", "business")
        self.other_business = self.create_user("other_business", "business")
        self.customer = self.create_user("customer", "customer")
        self.other_customer = self.create_user("other_customer", "customer")
        self.review = self.create_review(self.business, self.customer)
        self.list_url = reverse("review-list")
        self.detail_url = reverse(
            "review-detail",
            kwargs={"pk": self.review.pk},
        )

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
        """Authenticate the API client using the user's token."""
        token = Token.objects.get(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def create_review(self, business_user, reviewer, rating=4):
        """Create a review for the specified business user."""
        return Review.objects.create(
            business_user=business_user,
            reviewer=reviewer,
            rating=rating,
            description="Excellent service and fast delivery.",
        )

    def get_review_data(self):
        """Return valid request data for review creation."""
        return {
            "business_user": self.other_business.pk,
            "rating": 5,
            "description": "Excellent communication and service.",
        }


class ReviewListTests(ReviewTestBase):
    """Test listing reviews and related access permissions."""

    def test_customer_can_list_reviews(self):
        """Allow authenticated customers to retrieve reviews."""
        self.authenticate(self.customer)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_business_can_list_reviews(self):
        """Allow authenticated business users to retrieve reviews."""
        self.authenticate(self.business)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_anonymous_user_cannot_list_reviews(self):
        """Reject unauthenticated review list requests."""
        response = self.client.get(self.list_url)
        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_user_without_profile_can_list_reviews(self):
        """Allow authenticated users without profiles to read reviews."""
        Profile.objects.filter(user=self.customer).delete()
        self.authenticate(self.customer)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_review_list_is_not_paginated(self):
        """Return reviews as an unpaginated list."""
        self.authenticate(self.customer)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsInstance(response.data, list)

    def test_review_list_contains_all_reviews(self):
        """Return reviews regardless of the authenticated reviewer."""
        self.create_review(self.other_business, self.other_customer)
        self.authenticate(self.customer)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

    def test_review_list_response_fields(self):
        """Return exactly the documented review response fields."""
        self.authenticate(self.customer)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        expected_fields = {
            "id",
            "business_user",
            "reviewer",
            "rating",
            "description",
            "created_at",
            "updated_at",
        }
        self.assertEqual(set(response.data[0]), expected_fields)

    def test_review_list_response_values(self):
        """Return the correct stored review values."""
        self.authenticate(self.customer)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data[0]
        self.assertEqual(data["id"], self.review.pk)
        self.assertEqual(data["business_user"], self.business.pk)
        self.assertEqual(data["reviewer"], self.customer.pk)
        self.assertEqual(data["rating"], self.review.rating)
        self.assertEqual(data["description"], self.review.description)

    def test_review_list_default_ordering(self):
        """Return the most recently updated reviews first."""
        new_review = self.create_review(self.other_business, self.other_customer)
        self.authenticate(self.customer)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data[0]["id"], new_review.pk)
        self.assertEqual(response.data[1]["id"], self.review.pk)

    def test_review_list_empty(self):
        """Return an empty list when no reviews exist."""
        Review.objects.all().delete()
        self.authenticate(self.customer)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])


class ReviewFilterTests(ReviewTestBase):
    """Test review filtering and ordering functionality."""

    def setUp(self):
        """Create additional reviews for filtering and ordering."""
        super().setUp()
        self.second_review = self.create_review(
            self.business, self.other_customer, rating=2
        )
        self.third_review = self.create_review(
            self.other_business, self.customer, rating=5
        )
        self.authenticate(self.customer)

    def test_filter_by_business_user_id(self):
        """Return only reviews for the requested business user."""
        response = self.client.get(
            self.list_url, {"business_user_id": self.business.pk}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
        for review in response.data:
            self.assertEqual(review["business_user"], self.business.pk)

    def test_filter_by_reviewer_id(self):
        """Return only reviews written by the requested reviewer."""
        response = self.client.get(self.list_url, {"reviewer_id": self.customer.pk})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
        for review in response.data:
            self.assertEqual(review["reviewer"], self.customer.pk)

    def test_combined_filters(self):
        """Apply business user and reviewer filters together."""
        response = self.client.get(
            self.list_url,
            {
                "business_user_id": self.business.pk,
                "reviewer_id": self.customer.pk,
            },
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], self.review.pk)

    def test_filter_nonexistent_business_user(self):
        """Return an empty list for an unknown business user."""
        response = self.client.get(self.list_url, {"business_user_id": 999999})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_filter_nonexistent_reviewer(self):
        """Return an empty list for an unknown reviewer."""
        response = self.client.get(self.list_url, {"reviewer_id": 999999})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_invalid_business_user_id(self):
        """Reject invalid business user identifiers."""
        for value in ("invalid", "1.5", "-1", "0"):
            with self.subTest(value=value):
                response = self.client.get(self.list_url, {"business_user_id": value})
                self.assertEqual(
                    response.status_code,
                    status.HTTP_400_BAD_REQUEST,
                )

    def test_invalid_reviewer_id(self):
        """Reject invalid reviewer identifiers."""
        for value in ("invalid", "1.5", "-1", "0"):
            with self.subTest(value=value):
                response = self.client.get(self.list_url, {"reviewer_id": value})
                self.assertEqual(
                    response.status_code,
                    status.HTTP_400_BAD_REQUEST,
                )

    def test_empty_filter_values(self):
        """Ignore empty filter parameters."""
        response = self.client.get(
            self.list_url,
            {
                "business_user_id": "",
                "reviewer_id": "",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 3)

    def test_ordering_by_rating_ascending(self):
        """Return reviews ordered by increasing rating."""
        response = self.client.get(self.list_url, {"ordering": "rating"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ratings = [review["rating"] for review in response.data]
        self.assertEqual(ratings, [2, 4, 5])

    def test_ordering_by_rating_descending(self):
        """Return reviews ordered by decreasing rating."""
        response = self.client.get(self.list_url, {"ordering": "-rating"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ratings = [review["rating"] for review in response.data]
        self.assertEqual(ratings, [5, 4, 2])

    def test_ordering_by_updated_at_ascending(self):
        """Return the least recently updated reviews first."""
        response = self.client.get(self.list_url, {"ordering": "updated_at"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        review_ids = [review["id"] for review in response.data]
        self.assertEqual(
            review_ids,
            [
                self.review.pk,
                self.second_review.pk,
                self.third_review.pk,
            ],
        )

    def test_ordering_by_updated_at_descending(self):
        """Return the most recently updated reviews first."""
        response = self.client.get(self.list_url, {"ordering": "-updated_at"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        review_ids = [review["id"] for review in response.data]
        self.assertEqual(
            review_ids,
            [
                self.third_review.pk,
                self.second_review.pk,
                self.review.pk,
            ],
        )

    def test_invalid_ordering_field(self):
        """Use default ordering for unsupported ordering fields."""
        response = self.client.get(self.list_url, {"ordering": "description"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        review_ids = [review["id"] for review in response.data]
        self.assertEqual(
            review_ids,
            [
                self.third_review.pk,
                self.second_review.pk,
                self.review.pk,
            ],
        )

    def test_filter_with_ordering(self):
        """Combine business user filtering with rating ordering."""
        response = self.client.get(
            self.list_url,
            {
                "business_user_id": self.business.pk,
                "ordering": "-rating",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        review_ids = [review["id"] for review in response.data]
        self.assertEqual(
            review_ids,
            [
                self.review.pk,
                self.second_review.pk,
            ],
        )
