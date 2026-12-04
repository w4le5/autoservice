from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

User = get_user_model()

PASSWORD = "Str0ng-Pass-123"


class AuthTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="alice", email="alice@example.com", password=PASSWORD
        )

    def _login(self, username="alice", password=PASSWORD):
        return self.client.post(
            reverse("auth-login"),
            {"username": username, "password": password},
            format="json",
        )

    def test_register_ignores_role_and_creates_client(self):
        response = self.client.post(
            reverse("auth-register"),
            {
                "username": "mallory",
                "email": "mallory@example.com",
                "password": PASSWORD,
                "role": "admin",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertNotIn("password", response.data)
        created = User.objects.get(username="mallory")
        self.assertEqual(created.role, User.Role.CLIENT)
        self.assertFalse(created.is_staff)

    def test_register_duplicate_username_returns_400(self):
        response = self.client.post(
            reverse("auth-register"),
            {"username": "alice", "email": "x@example.com", "password": PASSWORD},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_returns_tokens_with_role_claim(self):
        response = self._login()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(AccessToken(response.data["access"])["role"], "client")

    def test_login_invalid_credentials_returns_401(self):
        response = self._login(password="wrong")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_blocked_user_cannot_login(self):
        self.user.is_active = False
        self.user.save()
        response = self._login()
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_blacklists_refresh(self):
        tokens = self._login().data
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        response = self.client.post(
            reverse("auth-logout"), {"refresh": tokens["refresh"]}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        self.client.credentials()
        response = self.client.post(
            reverse("auth-refresh"), {"refresh": tokens["refresh"]}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_old_refresh_does_not_work_after_rotation(self):
        old_refresh = self._login().data["refresh"]
        response = self.client.post(
            reverse("auth-refresh"), {"refresh": old_refresh}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotEqual(response.data["refresh"], old_refresh)

        response = self.client.post(
            reverse("auth-refresh"), {"refresh": old_refresh}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_without_token_returns_401(self):
        response = self.client.get(reverse("auth-me"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_returns_current_user(self):
        access = self._login().data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        response = self.client.get(reverse("auth-me"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["username"], "alice")
        self.assertEqual(response.data["role"], "client")
