"""Tests for POST /api/logout/ and POST /api/token/refresh/."""
from django.urls import reverse
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken

from .helpers import BaseAPITestCase, create_user


class TokenCookieTestCase(BaseAPITestCase):
    """Base class: a user with a valid refresh token."""

    def setUp(self):
        """Create a user and a refresh token for it."""
        super().setUp()
        self.user = create_user()
        self.refresh = RefreshToken.for_user(self.user)

    def send_refresh_cookie(self, value=None):
        """Put the refresh token (or another value) into the cookie."""
        self.client.cookies['refresh_token'] = value or str(self.refresh)


class LogoutTests(TokenCookieTestCase):
    """Log out: blacklist the refresh token and delete the cookies."""

    url = reverse('logout')

    def test_logout_success(self):
        """Logout answers 200 and empties both cookies."""
        self.send_refresh_cookie()
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('Logout successful', response.data['detail'])
        for name in ['access_token', 'refresh_token']:
            self.assertEqual(response.cookies[name].value, '')

    def test_logout_blacklists_refresh_token(self):
        """After logout the refresh token cannot be used any more."""
        self.send_refresh_cookie()
        self.client.post(self.url)
        self.send_refresh_cookie()
        response = self.client.post(reverse('token-refresh'))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_with_invalid_token_still_deletes_cookies(self):
        """A broken refresh token does not block the logout."""
        self.send_refresh_cookie('invalid-token')
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.cookies['refresh_token'].value, '')

    def test_logout_without_refresh_cookie(self):
        """Without refresh cookie the logout answers 400."""
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class TokenRefreshTests(TokenCookieTestCase):
    """Get a new access token with the refresh cookie."""

    url = reverse('token-refresh')

    def test_refresh_success(self):
        """A valid refresh cookie gives a new access cookie."""
        self.send_refresh_cookie()
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['detail'], 'Token refreshed')
        self.assertEqual(response.cookies['access_token'].value, response.data['access'])
        self.assertTrue(response.cookies['access_token']['httponly'])

    def test_refresh_without_cookie(self):
        """Without refresh cookie the answer is 400."""
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_refresh_invalid_token(self):
        """An invalid refresh token gives 401."""
        self.send_refresh_cookie('invalid-token')
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
