"""Tests for POST /api/password_reset/ and /api/password_confirm/."""
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.urls import reverse
from rest_framework import status

from auth_app.utils import encode_uid

from .helpers import PASSWORD, BaseAPITestCase, create_user

NEW_PASSWORD = 'Neues!Pass456'
RESET_MESSAGE = 'An email has been sent to reset your password.'


class PasswordResetTests(BaseAPITestCase):
    """Request a password reset email."""

    url = reverse('password-reset')

    def request_reset(self, email):
        """Send a reset request for the given email."""
        return self.client.post(self.url, {'email': email}, format='json')

    def test_reset_sends_email(self):
        """An existing user gets the mail with a link to the frontend."""
        create_user()
        response = self.request_reset('USER@example.com')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {'detail': RESET_MESSAGE})
        self.assertEqual(mail.outbox[0].to, ['user@example.com'])
        self.assertEqual(mail.outbox[0].subject, 'Reset your Password')
        self.assertIn('/pages/auth/confirm_password.html?uid=', mail.outbox[0].body)

    def test_reset_unknown_email_gives_same_answer(self):
        """An unknown email answers the same, but no mail is sent."""
        response = self.request_reset('nobody@example.com')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {'detail': RESET_MESSAGE})
        self.assertEqual(len(mail.outbox), 0)

    def test_reset_inactive_user_gets_no_email(self):
        """A not activated account gets no reset mail."""
        create_user(is_active=False)
        response = self.request_reset('user@example.com')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 0)

    def test_reset_invalid_email(self):
        """The email must have a valid format."""
        response = self.request_reset('no-email')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class PasswordConfirmTests(BaseAPITestCase):
    """Set a new password with the link from the email."""

    def setUp(self):
        """Create a user and a valid reset link."""
        super().setUp()
        self.user = create_user()
        self.uid = encode_uid(self.user)
        self.token = default_token_generator.make_token(self.user)

    def confirm(self, token=None, **changes):
        """Send the new password; changes override the defaults."""
        data = {'new_password': NEW_PASSWORD, 'confirm_password': NEW_PASSWORD}
        data.update(changes)
        url = reverse('password-confirm', args=[self.uid, token or self.token])
        return self.client.post(url, data, format='json')

    def test_confirm_sets_new_password(self):
        """The new password works, the old one not any more."""
        response = self.confirm()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {'detail': 'Your Password has been successfully reset.'})
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW_PASSWORD))
        self.assertFalse(self.user.check_password(PASSWORD))

    def test_confirm_link_works_only_once(self):
        """After the change the same link is invalid."""
        self.confirm()
        response = self.confirm()
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_confirm_invalid_token(self):
        """A wrong token is rejected and the password stays."""
        response = self.confirm(token='wrong-token')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_confirm_passwords_do_not_match(self):
        """Both new passwords must be identical."""
        response = self.confirm(confirm_password='Anders!Pass789')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('confirm_password', response.data)

    def test_confirm_weak_password(self):
        """Django's password validators reject a weak password."""
        response = self.confirm(new_password='1234', confirm_password='1234')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('new_password', response.data)

    def test_confirm_missing_fields(self):
        """Both password fields are required."""
        url = reverse('password-confirm', args=[self.uid, self.token])
        response = self.client.post(url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('new_password', response.data)
        self.assertIn('confirm_password', response.data)
