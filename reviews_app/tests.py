"""Automated tests for review functionality."""

from django.contrib.auth.models import User
from django.urls import reverse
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
