"""Automated tests for platform information endpoints."""

from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework.test import APITestCase

from auth_app.models import Profile
from offers_app.models import Offer
from reviews_app.models import Review


class BaseInfoTestBase(APITestCase):
    """Provide shared test data for platform statistics tests."""

    def setUp(self):
        """Create users, profiles, offers, and reviews."""
        self.url = reverse("base-info")
        self.business = self.create_user("business", "business")
        self.other_business = self.create_user("other_business", "business")
        self.customer = self.create_user("customer", "customer")
        self.other_customer = self.create_user("other_customer", "customer")
        self.offer = self.create_offer(self.business)
        self.other_offer = self.create_offer(self.other_business)
        self.review = self.create_review(self.business, self.customer, 4)
        self.other_review = self.create_review(
            self.other_business, self.other_customer, 5
        )

    def create_user(self, username, profile_type):
        """Create a user with the specified profile type."""
        user = User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            password="SecurePassword123!",
        )
        Profile.objects.create(user=user, type=profile_type)
        return user

    def create_offer(self, business_user):
        """Create an offer assigned to the specified business user."""
        return Offer.objects.create(
            user=business_user,
            title="Website Design",
            description="Professional website development.",
        )

    def create_review(self, business_user, reviewer, rating):
        """Create a review with the specified rating."""
        return Review.objects.create(
            business_user=business_user,
            reviewer=reviewer,
            rating=rating,
            description="Excellent service and communication.",
        )
