"""Automated tests for review functionality."""

from unittest.mock import patch

from django.contrib.auth.models import User
from django.db import IntegrityError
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


class ReviewCreateTests(ReviewTestBase):
    """Test review creation, validation, and access permissions."""

    def test_customer_can_create_review(self):
        """Allow customers to create reviews for business users."""
        self.authenticate(self.customer)
        response = self.client.post(
            self.list_url, self.get_review_data(), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Review.objects.count(), 2)

    def test_anonymous_user_cannot_create_review(self):
        """Reject unauthenticated review creation requests."""
        response = self.client.post(
            self.list_url, self.get_review_data(), format="json"
        )
        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_business_cannot_create_review(self):
        """Prevent business users from creating reviews."""
        self.authenticate(self.business)
        response = self.client.post(
            self.list_url, self.get_review_data(), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_user_without_profile_cannot_create_review(self):
        """Prevent users without profiles from creating reviews."""
        Profile.objects.filter(user=self.customer).delete()
        self.authenticate(self.customer)
        response = self.client.post(
            self.list_url, self.get_review_data(), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_reviewer_is_assigned_automatically(self):
        """Assign the authenticated customer as the reviewer."""
        self.authenticate(self.customer)
        response = self.client.post(
            self.list_url, self.get_review_data(), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        review = Review.objects.get(pk=response.data["id"])
        self.assertEqual(review.reviewer_id, self.customer.pk)

    def test_reviewer_cannot_be_manipulated(self):
        """Ignore manually submitted reviewer identifiers."""
        self.authenticate(self.customer)
        data = self.get_review_data()
        data["reviewer"] = self.other_customer.pk
        response = self.client.post(self.list_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["reviewer"], self.customer.pk)

    def test_created_review_values(self):
        """Store the submitted review values correctly."""
        self.authenticate(self.customer)
        data = self.get_review_data()
        response = self.client.post(self.list_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        review = Review.objects.get(pk=response.data["id"])
        self.assertEqual(review.business_user_id, data["business_user"])
        self.assertEqual(review.rating, data["rating"])
        self.assertEqual(review.description, data["description"])

    def test_create_response_fields(self):
        """Return the complete documented review response."""
        self.authenticate(self.customer)
        response = self.client.post(
            self.list_url, self.get_review_data(), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        expected_fields = {
            "id",
            "business_user",
            "reviewer",
            "rating",
            "description",
            "created_at",
            "updated_at",
        }
        self.assertEqual(set(response.data), expected_fields)

    def test_duplicate_review_is_rejected(self):
        """Prevent customers from reviewing a business twice."""
        self.authenticate(self.customer)
        data = self.get_review_data()
        data["business_user"] = self.business.pk
        response = self.client.post(self.list_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Review.objects.count(), 1)

    def test_different_customer_can_review_same_business(self):
        """Allow different customers to review the same business."""
        self.authenticate(self.other_customer)
        data = self.get_review_data()
        data["business_user"] = self.business.pk
        response = self.client.post(self.list_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Review.objects.count(), 2)

    def test_nonexistent_business_user_is_rejected(self):
        """Reject reviews for nonexistent users."""
        self.authenticate(self.customer)
        data = self.get_review_data()
        data["business_user"] = 999999
        response = self.client.post(self.list_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_customer_cannot_be_reviewed(self):
        """Reject customers as review targets."""
        self.authenticate(self.customer)
        data = self.get_review_data()
        data["business_user"] = self.other_customer.pk
        response = self.client.post(self.list_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_user_without_profile_cannot_be_reviewed(self):
        """Reject review targets without business profiles."""
        Profile.objects.filter(user=self.other_business).delete()
        self.authenticate(self.customer)
        response = self.client.post(
            self.list_url, self.get_review_data(), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_missing_required_fields(self):
        """Reject requests with missing required review fields."""
        self.authenticate(self.customer)
        for field in ("business_user", "rating", "description"):
            with self.subTest(field=field):
                data = self.get_review_data()
                data.pop(field)
                response = self.client.post(self.list_url, data, format="json")
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_rating_values(self):
        """Reject ratings outside the supported integer range."""
        self.authenticate(self.customer)
        for value in (0, -1, 6, 1.5, "invalid", None):
            with self.subTest(value=value):
                data = self.get_review_data()
                data["rating"] = value
                response = self.client.post(self.list_url, data, format="json")
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_minimum_rating_is_accepted(self):
        """Accept the minimum supported rating."""
        self.authenticate(self.customer)
        data = self.get_review_data()
        data["rating"] = 1
        response = self.client.post(self.list_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["rating"], 1)

    def test_maximum_rating_is_accepted(self):
        """Accept the maximum supported rating."""
        self.authenticate(self.customer)
        data = self.get_review_data()
        data["rating"] = 5
        response = self.client.post(self.list_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["rating"], 5)

    def test_invalid_description_values(self):
        """Reject empty, whitespace-only, and null descriptions."""
        self.authenticate(self.customer)
        for value in ("", "   ", None):
            with self.subTest(value=value):
                data = self.get_review_data()
                data["description"] = value
                response = self.client.post(self.list_url, data, format="json")
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_business_user_values(self):
        """Reject invalid business user identifiers."""
        self.authenticate(self.customer)
        for value in (0, -1, "invalid", None):
            with self.subTest(value=value):
                data = self.get_review_data()
                data["business_user"] = value
                response = self.client.post(self.list_url, data, format="json")
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_empty_request_is_rejected(self):
        """Reject review creation without request data."""
        self.authenticate(self.customer)
        response = self.client.post(self.list_url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_integrity_error_is_handled(self):
        """Return a validation error when review creation fails."""
        self.authenticate(self.customer)
        with patch(
            "reviews_app.api.serializers.Review.objects.create",
            side_effect=IntegrityError,
        ):
            response = self.client.post(
                self.list_url, self.get_review_data(), format="json"
            )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Review.objects.count(), 1)
