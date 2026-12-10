"""Tests for POST /api/login/."""
from django.urls import reverse
from rest_framework import status

from .helpers import PASSWORD, BaseAPITestCase, create_user

GENERIC_ERROR = 'Please check your input and try again.'


class LoginTests(BaseAPITestCase):
    """Log in with email and password."""

    url = reverse('login')

    def setUp(self):
        """Create an active user."""
        super().setUp()
        self.user = create_user()

    def login(self, email='user@example.com', password=PASSWORD):
        """Send a login request."""
        data = {'email': email, 'password': password}
        return self.client.post(self.url, data, format='json')

    def test_login_success(self):
        """Valid data returns the user and the success message."""
        response = self.login()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {
            'detail': 'Login successful',
            'user': {'id': self.user.id, 'username': 'user@example.com'},
        })

    def test_login_sets_httponly_cookies(self):
        """Access and refresh token are set as HttpOnly cookies."""
        response = self.login()
        for name in ['access_token', 'refresh_token']:
            self.assertTrue(response.cookies[name].value)
            self.assertTrue(response.cookies[name]['httponly'])

    def test_login_email_is_case_insensitive(self):
        """The email may be typed in upper case."""
        response = self.login(email='USER@example.com')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_login_wrong_password(self):
        """A wrong password gives a generic error and no cookies."""
        response = self.login(password='Falsch!Pass123')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['non_field_errors'][0], GENERIC_ERROR)
        self.assertNotIn('access_token', response.cookies)

    def test_login_unknown_email(self):
        """An unknown email gives the same generic error."""
        response = self.login(email='nobody@example.com')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['non_field_errors'][0], GENERIC_ERROR)

    def test_login_inactive_user(self):
        """A not yet activated account cannot log in."""
        create_user('inactive@example.com', is_active=False)
        response = self.login(email='inactive@example.com')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['non_field_errors'][0], GENERIC_ERROR)

    def test_login_missing_fields(self):
        """Email and password are required."""
        response = self.client.post(self.url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', response.data)
        self.assertIn('password', response.data)
