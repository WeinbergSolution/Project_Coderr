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
