"""Tests for GET /api/activate/<uidb64>/<token>/."""
from django.urls import reverse
from rest_framework import status

from auth_app.tokens import account_activation_token
from auth_app.utils import encode_uid

from .helpers import BaseAPITestCase, create_user


class ActivationTests(BaseAPITestCase):
    """Activate an account with the link from the email."""

    def setUp(self):
        """Create an inactive user and a valid activation token."""
        super().setUp()
        self.user = create_user(is_active=False)
        self.uid = encode_uid(self.user)
        self.token = account_activation_token.make_token(self.user)

    def activate(self, uid=None, token=None):
        """Call the activation endpoint (default: valid uid and token)."""
        url = reverse('activate', args=[uid or self.uid, token or self.token])
        return self.client.get(url)

    def test_activate_success(self):
        """A valid link activates the account."""
        response = self.activate()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {'message': 'Account successfully activated.'})
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)

    def test_activate_link_works_only_once(self):
        """The same link cannot be used a second time."""
        self.activate()
        response = self.activate()
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_activate_invalid_token(self):
        """A wrong token is rejected and the user stays inactive."""
        response = self.activate(token='wrong-token')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data, {'message': 'Activation failed.'})
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)

    def test_activate_invalid_uid(self):
        """A uid that cannot be decoded is rejected."""
        response = self.activate(uid='not-base64')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_activate_unknown_user(self):
        """A valid uid of a user that does not exist is rejected."""
        other = create_user('other@example.com', is_active=False)
        uid = encode_uid(other)
        other.delete()
        response = self.activate(uid=uid)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
