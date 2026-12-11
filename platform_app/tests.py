"""Automated tests for platform information endpoints."""

from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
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


class BaseInfoTests(BaseInfoTestBase):
    """Test public platform statistics and aggregation results."""

    def test_anonymous_user_can_access_statistics(self):
        """Allow unauthenticated access to platform statistics."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_authenticated_customer_can_access_statistics(self):
        """Allow customers to retrieve platform statistics."""
        token = Token.objects.create(user=self.customer)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_authenticated_business_can_access_statistics(self):
        """Allow business users to retrieve platform statistics."""
        token = Token.objects.create(user=self.business)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_invalid_token_does_not_prevent_access(self):
        """Allow public access even with an invalid token."""
        self.client.credentials(HTTP_AUTHORIZATION="Token invalid-token")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_response_contains_expected_fields(self):
        """Return exactly the documented platform statistics fields."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        expected_fields = {
            "review_count",
            "average_rating",
            "business_profile_count",
            "offer_count",
        }
        self.assertEqual(set(response.data), expected_fields)

    def test_response_field_types(self):
        """Return numeric values using the expected data types."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsInstance(response.data["review_count"], int)
        self.assertIsInstance(response.data["average_rating"], float)
        self.assertIsInstance(response.data["business_profile_count"], int)
        self.assertIsInstance(response.data["offer_count"], int)

    def test_review_count(self):
        """Return the total number of existing reviews."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["review_count"], 2)

    def test_average_rating(self):
        """Return the average rating across all reviews."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["average_rating"], 4.5)

    def test_average_rating_is_rounded(self):
        """Round the average rating to one decimal place."""
        self.create_review(self.business, self.other_customer, 5)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["average_rating"], 4.7)

    def test_average_rating_rounds_down(self):
        """Round down when the calculated average requires it."""
        self.create_review(self.business, self.other_customer, 4)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["average_rating"], 4.3)

    def test_business_profile_count(self):
        """Return the total number of business profiles."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["business_profile_count"], 2)

    def test_customer_profiles_are_not_counted(self):
        """Exclude customer profiles from business statistics."""
        self.create_user("additional_customer", "customer")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["business_profile_count"], 2)

    def test_users_without_profiles_are_not_counted(self):
        """Exclude users without profiles from business statistics."""
        User.objects.create_user(username="without_profile")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["business_profile_count"], 2)

    def test_offer_count(self):
        """Return the total number of existing offers."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["offer_count"], 2)

    def test_statistics_without_reviews(self):
        """Return zero review statistics when no reviews exist."""
        Review.objects.all().delete()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["review_count"], 0)
        self.assertEqual(response.data["average_rating"], 0.0)

    def test_statistics_without_offers(self):
        """Return zero offers when no offers exist."""
        Offer.objects.all().delete()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["offer_count"], 0)

    def test_statistics_without_business_profiles(self):
        """Return zero business profiles when none exist."""
        Profile.objects.filter(type=Profile.ProfileType.BUSINESS).delete()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["business_profile_count"], 0)

    def test_statistics_with_empty_database(self):
        """Return zero values when no platform data exists."""
        User.objects.all().delete()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data,
            {
                "review_count": 0,
                "average_rating": 0.0,
                "business_profile_count": 0,
                "offer_count": 0,
            },
        )

    def test_statistics_after_review_creation(self):
        """Update review statistics after creating a review."""
        self.client.get(self.url)
        self.create_review(self.business, self.other_customer, 3)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["review_count"], 3)
        self.assertEqual(response.data["average_rating"], 4.0)

    def test_statistics_after_review_update(self):
        """Update the average rating after modifying a review."""
        self.client.get(self.url)
        self.review.rating = 1
        self.review.save()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["average_rating"], 3.0)

    def test_statistics_after_review_deletion(self):
        """Update review statistics after deleting a review."""
        self.client.get(self.url)
        self.review.delete()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["review_count"], 1)
        self.assertEqual(response.data["average_rating"], 5.0)

    def test_statistics_after_offer_creation(self):
        """Update the offer count after creating an offer."""
        self.client.get(self.url)
        self.create_offer(self.business)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["offer_count"], 3)

    def test_statistics_after_offer_deletion(self):
        """Update the offer count after deleting an offer."""
        self.client.get(self.url)
        self.offer.delete()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["offer_count"], 1)

    def test_statistics_after_business_creation(self):
        """Update statistics after creating a business profile."""
        self.client.get(self.url)
        self.create_user("additional_business", "business")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["business_profile_count"], 3)

    def test_statistics_after_business_deletion(self):
        """Update statistics after deleting a business user."""
        self.client.get(self.url)
        self.business.delete()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["business_profile_count"], 1)
        self.assertEqual(response.data["offer_count"], 1)
        self.assertEqual(response.data["review_count"], 1)
        self.assertEqual(response.data["average_rating"], 5.0)

    def test_unsupported_http_methods(self):
        """Reject unsupported write operations."""
        for method in ("post", "put", "patch", "delete"):
            with self.subTest(method=method):
                response = getattr(self.client, method)(self.url)
                self.assertEqual(
                    response.status_code,
                    status.HTTP_405_METHOD_NOT_ALLOWED,
                )

    def test_statistics_use_three_database_queries(self):
        """Retrieve platform statistics using three database queries."""
        with self.assertNumQueries(3):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
