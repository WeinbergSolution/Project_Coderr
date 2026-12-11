"""Automated tests for review functionality."""

from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser, User
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIRequestFactory, APITestCase

from auth_app.models import Profile
from reviews_app.api.permissions import (
    IsCustomerOrReadOnly,
    IsReviewerOrReadOnly,
)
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
        new_review = self.create_review(
            self.other_business, self.other_customer
        )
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
        response = self.client.get(
            self.list_url, {"reviewer_id": self.customer.pk}
        )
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
                response = self.client.get(
                    self.list_url, {"business_user_id": value}
                )
                self.assertEqual(
                    response.status_code,
                    status.HTTP_400_BAD_REQUEST,
                )

    def test_invalid_reviewer_id(self):
        """Reject invalid reviewer identifiers."""
        for value in ("invalid", "1.5", "-1", "0"):
            with self.subTest(value=value):
                response = self.client.get(
                    self.list_url, {"reviewer_id": value}
                )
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
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )

    def test_invalid_rating_values(self):
        """Reject ratings outside the supported integer range."""
        self.authenticate(self.customer)
        for value in (0, -1, 6, 1.5, "invalid", None):
            with self.subTest(value=value):
                data = self.get_review_data()
                data["rating"] = value
                response = self.client.post(self.list_url, data, format="json")
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )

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
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )

    def test_invalid_business_user_values(self):
        """Reject invalid business user identifiers."""
        self.authenticate(self.customer)
        for value in (0, -1, "invalid", None):
            with self.subTest(value=value):
                data = self.get_review_data()
                data["business_user"] = value
                response = self.client.post(self.list_url, data, format="json")
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )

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


class ReviewUpdateTests(ReviewTestBase):
    """Test review updates, validation, and ownership permissions."""

    def test_reviewer_can_update_review(self):
        """Allow reviewers to update their own reviews."""
        self.authenticate(self.customer)
        data = {"rating": 5, "description": "Updated review."}
        response = self.client.patch(self.detail_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.review.refresh_from_db()
        self.assertEqual(self.review.rating, 5)
        self.assertEqual(self.review.description, data["description"])

    def test_update_rating_only(self):
        """Allow rating updates without changing the description."""
        self.authenticate(self.customer)
        description = self.review.description
        response = self.client.patch(
            self.detail_url, {"rating": 5}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.review.refresh_from_db()
        self.assertEqual(self.review.rating, 5)
        self.assertEqual(self.review.description, description)

    def test_update_description_only(self):
        """Allow description updates without changing the rating."""
        self.authenticate(self.customer)
        rating = self.review.rating
        response = self.client.patch(
            self.detail_url,
            {"description": "Updated description."},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.review.refresh_from_db()
        self.assertEqual(self.review.rating, rating)
        self.assertEqual(self.review.description, "Updated description.")

    def test_anonymous_user_cannot_update_review(self):
        """Reject unauthenticated review update requests."""
        response = self.client.patch(
            self.detail_url, {"rating": 5}, format="json"
        )
        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_other_customer_cannot_update_review(self):
        """Prevent customers from updating another user's review."""
        self.authenticate(self.other_customer)
        response = self.client.patch(
            self.detail_url, {"rating": 5}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_reviewed_business_cannot_update_review(self):
        """Prevent business users from modifying received reviews."""
        self.authenticate(self.business)
        response = self.client.patch(
            self.detail_url, {"rating": 5}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_other_business_cannot_update_review(self):
        """Prevent unrelated business users from updating reviews."""
        self.authenticate(self.other_business)
        response = self.client.patch(
            self.detail_url, {"rating": 5}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_nonexistent_review_cannot_be_updated(self):
        """Return not found when the requested review does not exist."""
        self.authenticate(self.customer)
        url = reverse("review-detail", kwargs={"pk": 999999})
        response = self.client.patch(url, {"rating": 5}, format="json")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_update_response_fields(self):
        """Return the complete documented review response."""
        self.authenticate(self.customer)
        response = self.client.patch(
            self.detail_url, {"rating": 5}, format="json"
        )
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
        self.assertEqual(set(response.data), expected_fields)

    def test_invalid_rating_values(self):
        """Reject invalid rating values during review updates."""
        self.authenticate(self.customer)
        for value in (0, -1, 6, 1.5, "invalid", None):
            with self.subTest(value=value):
                response = self.client.patch(
                    self.detail_url, {"rating": value}, format="json"
                )
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )

    def test_invalid_description_values(self):
        """Reject invalid descriptions during review updates."""
        self.authenticate(self.customer)
        for value in ("", "   ", None):
            with self.subTest(value=value):
                response = self.client.patch(
                    self.detail_url,
                    {"description": value},
                    format="json",
                )
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )

    def test_minimum_rating_is_accepted(self):
        """Accept the minimum supported rating during updates."""
        self.authenticate(self.customer)
        response = self.client.patch(
            self.detail_url, {"rating": 1}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["rating"], 1)

    def test_maximum_rating_is_accepted(self):
        """Accept the maximum supported rating during updates."""
        self.authenticate(self.customer)
        response = self.client.patch(
            self.detail_url, {"rating": 5}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["rating"], 5)

    def test_reviewer_cannot_be_changed(self):
        """Reject attempts to modify the original reviewer."""
        self.authenticate(self.customer)
        response = self.client.patch(
            self.detail_url,
            {"reviewer": self.other_customer.pk},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.review.refresh_from_db()
        self.assertEqual(self.review.reviewer_id, self.customer.pk)

    def test_business_user_cannot_be_changed(self):
        """Reject attempts to modify the reviewed business user."""
        self.authenticate(self.customer)
        response = self.client.patch(
            self.detail_url,
            {"business_user": self.other_business.pk},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.review.refresh_from_db()
        self.assertEqual(self.review.business_user_id, self.business.pk)

    def test_read_only_fields_cannot_be_changed(self):
        """Reject modifications to identifiers and timestamps."""
        self.authenticate(self.customer)
        for field in ("id", "created_at", "updated_at"):
            with self.subTest(field=field):
                response = self.client.patch(
                    self.detail_url, {field: "invalid"}, format="json"
                )
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )

    def test_unknown_field_is_rejected(self):
        """Reject unsupported fields during review updates."""
        self.authenticate(self.customer)
        response = self.client.patch(
            self.detail_url, {"unknown_field": "value"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_empty_update_is_rejected(self):
        """Reject review updates without writable fields."""
        self.authenticate(self.customer)
        response = self.client.patch(self.detail_url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_update_does_not_modify_review(self):
        """Preserve stored values when update validation fails."""
        self.authenticate(self.customer)
        rating = self.review.rating
        response = self.client.patch(
            self.detail_url,
            {"rating": 5, "reviewer": self.other_customer.pk},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.review.refresh_from_db()
        self.assertEqual(self.review.rating, rating)

    def test_created_at_remains_unchanged(self):
        """Preserve the original review creation timestamp."""
        self.authenticate(self.customer)
        created_at = self.review.created_at
        response = self.client.patch(
            self.detail_url, {"rating": 5}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.review.refresh_from_db()
        self.assertEqual(self.review.created_at, created_at)

    def test_updated_at_is_updated(self):
        """Refresh the modification timestamp after a valid update."""
        self.authenticate(self.customer)
        Review.objects.filter(pk=self.review.pk).update(
            updated_at=self.review.updated_at.replace(year=2000)
        )
        self.review.refresh_from_db()
        updated_at = self.review.updated_at
        response = self.client.patch(
            self.detail_url, {"rating": 5}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.review.refresh_from_db()
        self.assertGreater(self.review.updated_at, updated_at)

    def test_put_method_is_not_allowed(self):
        """Reject full review replacement requests."""
        self.authenticate(self.customer)
        response = self.client.put(
            self.detail_url, {"rating": 5}, format="json"
        )
        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def test_get_method_is_not_allowed(self):
        """Reject individual review retrieval requests."""
        self.authenticate(self.customer)
        response = self.client.get(self.detail_url)
        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def test_post_method_is_not_allowed(self):
        """Reject creation requests on the review detail endpoint."""
        self.authenticate(self.customer)
        response = self.client.post(
            self.detail_url, self.get_review_data(), format="json"
        )
        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class ReviewDeleteTests(ReviewTestBase):
    """Test review deletion and ownership permissions."""

    def test_reviewer_can_delete_review(self):
        """Allow reviewers to delete their own reviews."""
        self.authenticate(self.customer)
        response = self.client.delete(self.detail_url)
        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

    def test_deleted_review_is_removed_from_database(self):
        """Remove the deleted review from the database."""
        self.authenticate(self.customer)
        response = self.client.delete(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Review.objects.filter(pk=self.review.pk).exists())

    def test_delete_response_has_no_content(self):
        """Return an empty response after successful deletion."""
        self.authenticate(self.customer)
        response = self.client.delete(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(response.content, b"")

    def test_anonymous_user_cannot_delete_review(self):
        """Reject unauthenticated review deletion requests."""
        response = self.client.delete(self.detail_url)
        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertTrue(Review.objects.filter(pk=self.review.pk).exists())

    def test_other_customer_cannot_delete_review(self):
        """Prevent customers from deleting another user's review."""
        self.authenticate(self.other_customer)
        response = self.client.delete(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Review.objects.filter(pk=self.review.pk).exists())

    def test_reviewed_business_cannot_delete_review(self):
        """Prevent business users from deleting received reviews."""
        self.authenticate(self.business)
        response = self.client.delete(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Review.objects.filter(pk=self.review.pk).exists())

    def test_other_business_cannot_delete_review(self):
        """Prevent unrelated business users from deleting reviews."""
        self.authenticate(self.other_business)
        response = self.client.delete(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Review.objects.filter(pk=self.review.pk).exists())

    def test_nonexistent_review_cannot_be_deleted(self):
        """Return not found when the requested review does not exist."""
        self.authenticate(self.customer)
        url = reverse("review-detail", kwargs={"pk": 999999})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_review_cannot_be_deleted_twice(self):
        """Return not found when deleting an already removed review."""
        self.authenticate(self.customer)
        response = self.client.delete(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        response = self.client.delete(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_deletion_preserves_other_reviews(self):
        """Preserve unrelated reviews when deleting a review."""
        other_review = self.create_review(self.business, self.other_customer)
        self.authenticate(self.customer)
        response = self.client.delete(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertTrue(Review.objects.filter(pk=other_review.pk).exists())
        self.assertEqual(Review.objects.count(), 1)

    def test_customer_can_review_business_again_after_deletion(self):
        """Allow a new review after deleting the previous review."""
        self.authenticate(self.customer)
        response = self.client.delete(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        data = self.get_review_data()
        data["business_user"] = self.business.pk
        response = self.client.post(self.list_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Review.objects.count(), 1)


class ReviewModelTests(ReviewTestBase):
    """Test review model validation and database relationships."""

    def test_review_string_representation(self):
        """Return the reviewer and rating in the string representation."""
        representation = str(self.review)
        self.assertIn(self.customer.username, representation)
        self.assertIn(str(self.review.rating), representation)

    def test_review_business_user_relationship(self):
        """Associate the review with the correct business user."""
        self.assertEqual(self.review.business_user, self.business)

    def test_review_reviewer_relationship(self):
        """Associate the review with the correct reviewer."""
        self.assertEqual(self.review.reviewer, self.customer)

    def test_business_received_reviews_relationship(self):
        """Access received reviews through the business user."""
        self.assertIn(
            self.review,
            self.business.received_reviews.all(),
        )

    def test_customer_written_reviews_relationship(self):
        """Access written reviews through the reviewer."""
        self.assertIn(
            self.review,
            self.customer.written_reviews.all(),
        )

    def test_minimum_rating_validation(self):
        """Accept the minimum valid rating."""
        self.review.rating = 1
        self.review.full_clean()

    def test_maximum_rating_validation(self):
        """Accept the maximum valid rating."""
        self.review.rating = 5
        self.review.full_clean()

    def test_rating_below_minimum_is_invalid(self):
        """Reject ratings below the minimum allowed value."""
        self.review.rating = 0
        with self.assertRaises(ValidationError) as context:
            self.review.full_clean()
        self.assertIn("rating", context.exception.message_dict)

    def test_rating_above_maximum_is_invalid(self):
        """Reject ratings above the maximum allowed value."""
        self.review.rating = 6
        with self.assertRaises(ValidationError) as context:
            self.review.full_clean()
        self.assertIn("rating", context.exception.message_dict)

    def test_empty_description_is_invalid(self):
        """Reject reviews without a description."""
        self.review.description = ""
        with self.assertRaises(ValidationError) as context:
            self.review.full_clean()
        self.assertIn("description", context.exception.message_dict)

    def test_duplicate_review_violates_unique_constraint(self):
        """Prevent duplicate reviews at the database level."""
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.create_review(self.business, self.customer)
        self.assertEqual(Review.objects.count(), 1)

    def test_different_reviewers_can_review_same_business(self):
        """Allow multiple reviewers for the same business user."""
        review = self.create_review(self.business, self.other_customer)
        self.assertIsNotNone(review.pk)
        self.assertEqual(Review.objects.count(), 2)

    def test_reviewer_can_review_different_businesses(self):
        """Allow a reviewer to review different business users."""
        review = self.create_review(self.other_business, self.customer)
        self.assertIsNotNone(review.pk)
        self.assertEqual(Review.objects.count(), 2)

    def test_business_deletion_cascades_to_reviews(self):
        """Delete received reviews when a business user is deleted."""
        review_id = self.review.pk
        self.business.delete()
        self.assertFalse(Review.objects.filter(pk=review_id).exists())

    def test_reviewer_deletion_cascades_to_reviews(self):
        """Delete written reviews when the reviewer is deleted."""
        review_id = self.review.pk
        self.customer.delete()
        self.assertFalse(Review.objects.filter(pk=review_id).exists())

    def test_review_deletion_preserves_users(self):
        """Preserve both associated users when deleting a review."""
        business_id = self.business.pk
        reviewer_id = self.customer.pk
        self.review.delete()
        self.assertTrue(User.objects.filter(pk=business_id).exists())
        self.assertTrue(User.objects.filter(pk=reviewer_id).exists())

    def test_review_creation_timestamp_is_set(self):
        """Automatically assign the review creation timestamp."""
        self.assertIsNotNone(self.review.created_at)

    def test_review_update_timestamp_is_set(self):
        """Automatically assign the review modification timestamp."""
        self.assertIsNotNone(self.review.updated_at)

    def test_review_update_refreshes_timestamp(self):
        """Refresh the modification timestamp when saving a review."""
        Review.objects.filter(pk=self.review.pk).update(
            updated_at=self.review.updated_at.replace(year=2000)
        )
        self.review.refresh_from_db()
        previous_timestamp = self.review.updated_at
        self.review.rating = 5
        self.review.save()
        self.review.refresh_from_db()
        self.assertGreater(self.review.updated_at, previous_timestamp)


class ReviewPermissionTests(ReviewTestBase):
    """Test review permission classes independently of API views."""

    def setUp(self):
        """Initialize the request factory and permission instances."""
        super().setUp()
        self.factory = APIRequestFactory()
        self.customer_permission = IsCustomerOrReadOnly()
        self.reviewer_permission = IsReviewerOrReadOnly()

    def test_anonymous_user_has_no_permission(self):
        """Deny anonymous users access to review endpoints."""
        request = self.factory.get(self.list_url)
        request.user = AnonymousUser()
        self.assertFalse(
            self.customer_permission.has_permission(request, None)
        )

    def test_authenticated_user_has_read_permission(self):
        """Allow authenticated users to perform safe requests."""
        request = self.factory.get(self.list_url)
        request.user = self.business
        self.assertTrue(self.customer_permission.has_permission(request, None))

    def test_customer_has_create_permission(self):
        """Allow customers to create reviews."""
        request = self.factory.post(self.list_url)
        request.user = self.customer
        self.assertTrue(self.customer_permission.has_permission(request, None))

    def test_business_has_no_create_permission(self):
        """Prevent business users from creating reviews."""
        request = self.factory.post(self.list_url)
        request.user = self.business
        self.assertFalse(
            self.customer_permission.has_permission(request, None)
        )

    def test_user_without_profile_has_no_create_permission(self):
        """Prevent users without customer profiles from creating reviews."""
        Profile.objects.filter(user=self.customer).delete()
        request = self.factory.post(self.list_url)
        request.user = self.customer
        self.assertFalse(
            self.customer_permission.has_permission(request, None)
        )

    def test_safe_methods_have_object_permission(self):
        """Allow safe object requests regardless of review ownership."""
        for method in ("get", "head", "options"):
            with self.subTest(method=method):
                request = getattr(self.factory, method)(self.detail_url)
                request.user = self.other_customer
                self.assertTrue(
                    self.reviewer_permission.has_object_permission(
                        request, None, self.review
                    )
                )

    def test_reviewer_has_update_permission(self):
        """Allow reviewers to modify their own reviews."""
        request = self.factory.patch(self.detail_url)
        request.user = self.customer
        self.assertTrue(
            self.reviewer_permission.has_object_permission(
                request, None, self.review
            )
        )

    def test_other_customer_has_no_update_permission(self):
        """Prevent customers from modifying another user's review."""
        request = self.factory.patch(self.detail_url)
        request.user = self.other_customer
        self.assertFalse(
            self.reviewer_permission.has_object_permission(
                request, None, self.review
            )
        )

    def test_reviewer_has_delete_permission(self):
        """Allow reviewers to delete their own reviews."""
        request = self.factory.delete(self.detail_url)
        request.user = self.customer
        self.assertTrue(
            self.reviewer_permission.has_object_permission(
                request, None, self.review
            )
        )

    def test_business_has_no_delete_permission(self):
        """Prevent business users from deleting received reviews."""
        request = self.factory.delete(self.detail_url)
        request.user = self.business
        self.assertFalse(
            self.reviewer_permission.has_object_permission(
                request, None, self.review
            )
        )
