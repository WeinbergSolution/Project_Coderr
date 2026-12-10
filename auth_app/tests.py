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
