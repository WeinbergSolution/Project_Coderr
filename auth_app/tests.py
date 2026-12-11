"""Tests for authentication and user profile endpoints."""

from django.contrib.auth.models import User
from django.urls import reverse

from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from auth_app.models import Profile


class RegistrationTests(APITestCase):
    """Test user registration and registration validation."""

    def setUp(self):
        """Prepare valid registration data."""
        self.url = reverse("registration")
        self.data = {
            "username": "testuser",
            "email": "test@example.com",
            "password": "SecurePassword123!",
            "repeated_password": "SecurePassword123!",
            "type": "customer",
        }

    def test_customer_registration(self):
        """Ensure that a customer can register successfully."""
        response = self.client.post(self.url, self.data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(username=self.data["username"])
        self.assertEqual(user.profile.type, "customer")
        self.assertEqual(response.data["user_id"], user.pk)
        self.assertEqual(response.data["username"], user.username)
        self.assertEqual(response.data["email"], user.email)
        self.assertEqual(response.data["token"], user.auth_token.key)
        self.assertEqual(len(response.data), 4)

    def test_business_registration(self):
        """Ensure that a business user can register successfully."""
        self.data["type"] = "business"
        response = self.client.post(self.url, self.data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(username=self.data["username"])
        self.assertEqual(user.profile.type, "business")

    def test_password_is_hashed(self):
        """Ensure that passwords are not stored as plain text."""
        self.client.post(self.url, self.data)
        user = User.objects.get(username=self.data["username"])
        self.assertNotEqual(user.password, self.data["password"])
        self.assertTrue(user.check_password(self.data["password"]))

    def test_password_mismatch(self):
        """Reject registration when the passwords do not match."""
        self.data["repeated_password"] = "DifferentPassword123!"
        response = self.client.post(self.url, self.data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.exists())
        self.assertFalse(Profile.objects.exists())
        self.assertFalse(Token.objects.exists())

    def test_duplicate_username(self):
        """Reject registration with an existing username."""
        self.client.post(self.url, self.data)
        self.data["email"] = "another@example.com"
        response = self.client.post(self.url, self.data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(User.objects.count(), 1)

    def test_duplicate_email(self):
        """Reject registration with an existing email address."""
        self.client.post(self.url, self.data)
        self.data["username"] = "anotheruser"
        response = self.client.post(self.url, self.data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(User.objects.count(), 1)

    def test_invalid_email(self):
        """Reject registration with an invalid email address."""
        self.data["email"] = "invalid-email"
        response = self.client.post(self.url, self.data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_profile_type(self):
        """Reject registration with an unsupported profile type."""
        self.data["type"] = "admin"
        response = self.client.post(self.url, self.data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_missing_required_fields(self):
        """Reject registration when required fields are missing."""
        for field in self.data:
            with self.subTest(field=field):
                data = self.data.copy()
                data.pop(field)
                response = self.client.post(self.url, data)
                self.assertEqual(
                    response.status_code,
                    status.HTTP_400_BAD_REQUEST,
                )

    def test_weak_password(self):
        """Reject registration with a weak password."""
        self.data["password"] = "123"
        self.data["repeated_password"] = "123"
        response = self.client.post(self.url, self.data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class LoginTests(APITestCase):
    """Test user authentication and token management."""

    def setUp(self):
        """Create a user and prepare valid login credentials."""
        self.url = reverse("login")
        self.data = {
            "username": "testuser",
            "password": "SecurePassword123!",
        }
        self.user = User.objects.create_user(
            email="test@example.com",
            **self.data,
        )
        Profile.objects.create(user=self.user, type="customer")

    def test_successful_login(self):
        """Ensure that valid credentials return a token."""
        response = self.client.post(self.url, self.data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["username"], self.user.username)
        self.assertEqual(response.data["email"], self.user.email)
        self.assertEqual(response.data["user_id"], self.user.pk)
        token = Token.objects.get(user=self.user)
        self.assertEqual(response.data["token"], token.key)
        self.assertEqual(len(response.data), 4)

    def test_existing_token_is_reused(self):
        """Ensure that login reuses an existing authentication token."""
        token = Token.objects.create(user=self.user)
        response = self.client.post(self.url, self.data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["token"], token.key)
        self.assertEqual(Token.objects.count(), 1)

    def test_invalid_password(self):
        """Reject login with an incorrect password."""
        self.data["password"] = "WrongPassword123!"
        response = self.client.post(self.url, self.data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Token.objects.exists())

    def test_unknown_username(self):
        """Reject login with an unknown username."""
        self.data["username"] = "unknownuser"
        response = self.client.post(self.url, self.data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_missing_username(self):
        """Reject login without a username."""
        self.data.pop("username")
        response = self.client.post(self.url, self.data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_missing_password(self):
        """Reject login without a password."""
        self.data.pop("password")
        response = self.client.post(self.url, self.data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_inactive_user(self):
        """Reject login attempts from inactive users."""
        self.user.is_active = False
        self.user.save()
        response = self.client.post(self.url, self.data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class ProfileModelTests(APITestCase):
    """Test the profile model behavior."""

    def test_string_representation(self):
        """Ensure that the profile has a readable representation."""
        user = User.objects.create_user(username="testuser")
        profile = Profile.objects.create(user=user, type="customer")
        self.assertEqual(str(profile), "testuser (customer)")


class ProfileDetailTests(APITestCase):
    """Test profile retrieval, updates and access permissions."""

    def setUp(self):
        """Create profile owners and authenticate the requesting user."""
        self.user = User.objects.create_user(username="customer")
        self.profile = Profile.objects.create(user=self.user, type="customer")
        self.other_user = User.objects.create_user(username="business")
        self.other_profile = Profile.objects.create(
            user=self.other_user, type="business"
        )
        self.token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        self.url = reverse("profile-detail", args=[self.user.pk])

    def test_retrieve_own_profile(self):
        """Ensure that users can retrieve their own profiles."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["user"], self.user.pk)
        self.assertEqual(response.data["username"], self.user.username)
        self.assertEqual(response.data["type"], "customer")

    def test_retrieve_other_profile(self):
        """Ensure that users can retrieve other profiles."""
        url = reverse("profile-detail", args=[self.other_user.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["type"], "business")

    def test_empty_profile_fields(self):
        """Ensure that empty text fields are returned as empty strings."""
        response = self.client.get(self.url)
        fields = (
            "first_name",
            "last_name",
            "location",
            "tel",
            "description",
            "working_hours",
        )
        for field in fields:
            with self.subTest(field=field):
                self.assertEqual(response.data[field], "")

    def test_retrieve_without_authentication(self):
        """Reject profile retrieval without authentication."""
        self.client.credentials()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_retrieve_nonexistent_profile(self):
        """Return not found for a nonexistent profile."""
        response = self.client.get(reverse("profile-detail", args=[99999]))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_lookup_uses_user_id(self):
        """Ensure that profiles are retrieved by their user ID."""
        User.objects.create_user(username="without_profile")
        user = User.objects.create_user(username="additional_user")
        profile = Profile.objects.create(user=user, type="customer")
        self.assertNotEqual(profile.pk, user.pk)
        response = self.client.get(reverse("profile-detail", args=[user.pk]))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["user"], user.pk)

    def test_update_user_fields(self):
        """Ensure that associated user fields can be updated."""
        data = {
            "first_name": "Max",
            "last_name": "Mustermann",
            "email": "max@example.com",
        }
        response = self.client.patch(self.url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        for field, value in data.items():
            self.assertEqual(getattr(self.user, field), value)

    def test_update_profile_fields(self):
        """Ensure that profile-specific fields can be updated."""
        data = {
            "location": "Hamburg",
            "tel": "0123456789",
            "description": "Example description",
            "working_hours": "9-17",
        }
        response = self.client.patch(self.url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.profile.refresh_from_db()
        for field, value in data.items():
            self.assertEqual(getattr(self.profile, field), value)

    def test_update_other_profile(self):
        """Reject attempts to modify another user's profile."""
        url = reverse("profile-detail", args=[self.other_user.pk])
        response = self.client.patch(url, {"location": "Hamburg"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.other_profile.refresh_from_db()
        self.assertEqual(self.other_profile.location, "")

    def test_update_without_authentication(self):
        """Reject profile updates without authentication."""
        self.client.credentials()
        response = self.client.patch(self.url, {"location": "Hamburg"})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_update_duplicate_email(self):
        """Reject an email address belonging to another user."""
        self.other_user.email = "existing@example.com"
        self.other_user.save()
        response = self.client.patch(
            self.url, {"email": "existing@example.com"}
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_update_invalid_email(self):
        """Reject an invalid email address."""
        response = self.client.patch(self.url, {"email": "invalid"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_update_unchanged_email(self):
        """Allow users to retain their existing email address."""
        self.user.email = "customer@example.com"
        self.user.save()
        response = self.client.patch(self.url, {"email": self.user.email})
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_read_only_fields(self):
        """Ensure that read-only profile fields cannot be modified."""
        data = {"type": "business", "username": "changed"}
        response = self.client.patch(self.url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.profile.refresh_from_db()
        self.user.refresh_from_db()
        self.assertEqual(self.profile.type, "customer")
        self.assertEqual(self.user.username, "customer")

    def test_put_is_not_allowed(self):
        """Reject unsupported full profile updates."""
        response = self.client.put(self.url, {})
        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class ProfileListTests(APITestCase):
    """Test business and customer profile list endpoints."""

    def setUp(self):
        """Create customer and business profiles for list tests."""
        self.customer = User.objects.create_user(username="customer")
        self.business = User.objects.create_user(username="business")
        Profile.objects.create(user=self.customer, type="customer")
        Profile.objects.create(user=self.business, type="business")
        token = Token.objects.create(user=self.customer)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        self.business_url = reverse("business-profiles")
        self.customer_url = reverse("customer-profiles")

    def test_business_profile_list(self):
        """Ensure that only business profiles are returned."""
        response = self.client.get(self.business_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsInstance(response.data, list)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["user"], self.business.pk)
        self.assertEqual(response.data[0]["type"], "business")

    def test_customer_profile_list(self):
        """Ensure that only customer profiles are returned."""
        response = self.client.get(self.customer_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsInstance(response.data, list)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["user"], self.customer.pk)
        self.assertEqual(response.data[0]["type"], "customer")

    def test_business_response_fields(self):
        """Ensure that business profiles contain the expected fields."""
        response = self.client.get(self.business_url)
        expected = {
            "user",
            "username",
            "first_name",
            "last_name",
            "file",
            "location",
            "tel",
            "description",
            "working_hours",
            "type",
        }
        self.assertEqual(set(response.data[0]), expected)

    def test_customer_response_fields(self):
        """Ensure that customer profiles contain the expected fields."""
        response = self.client.get(self.customer_url)
        expected = {
            "user",
            "username",
            "first_name",
            "last_name",
            "file",
            "uploaded_at",
            "type",
        }
        self.assertEqual(set(response.data[0]), expected)

    def test_business_list_without_authentication(self):
        """Reject unauthenticated business profile requests."""
        self.client.credentials()
        response = self.client.get(self.business_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_customer_list_without_authentication(self):
        """Reject unauthenticated customer profile requests."""
        self.client.credentials()
        response = self.client.get(self.customer_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_empty_business_profile_list(self):
        """Return an empty list when no business profiles exist."""
        Profile.objects.filter(type="business").delete()
        response = self.client.get(self.business_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_empty_customer_profile_list(self):
        """Return an empty list when no customer profiles exist."""
        Profile.objects.filter(type="customer").delete()
        response = self.client.get(self.customer_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])
