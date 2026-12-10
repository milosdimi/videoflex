"""Tests for POST /api/register/ and the activation email."""
from django.contrib.auth.models import User
from django.core import mail
from django.urls import reverse
from rest_framework import status

from .helpers import PASSWORD, BaseAPITestCase, create_user


class RegistrationTests(BaseAPITestCase):
    """Sign up a new user."""

    url = reverse('register')

    def register(self, **changes):
        """Send a registration request; changes override the defaults."""
        data = {
            'email': 'New.User@example.com',
            'password': PASSWORD,
            'confirmed_password': PASSWORD,
        }
        data.update(changes)
        return self.client.post(self.url, data, format='json')

    def test_register_creates_inactive_user(self):
        """A valid sign up returns 201 and an inactive user."""
        response = self.register()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(username='new.user@example.com')
        self.assertFalse(user.is_active)
        self.assertEqual(response.data['user'], {'id': user.id, 'email': user.email})
        self.assertTrue(response.data['token'])

    def test_register_sends_activation_email(self):
        """The activation mail goes to the user and links to the frontend."""
        response = self.register()
        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.to, ['new.user@example.com'])
        self.assertEqual(email.subject, 'Confirm your email')
        self.assertIn('/pages/auth/activate.html?uid=', email.body)
        self.assertIn(response.data['token'], email.body)

    def test_activation_email_has_html_and_logo(self):
        """The mail has an HTML version and the inline logo."""
        self.register()
        email = mail.outbox[0]
        self.assertIn('Activate account', email.alternatives[0].content)
        self.assertEqual(email.attachments[0]['Content-ID'], '<logo>')

    def test_register_email_taken_shows_generic_error(self):
        """A used email (any case) gives only a generic error."""
        create_user('new.user@example.com')
        response = self.register()
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data['non_field_errors'][0],
            'Please check your input and try again.',
        )
        self.assertEqual(len(mail.outbox), 0)

    def test_register_passwords_do_not_match(self):
        """Different passwords are rejected."""
        response = self.register(confirmed_password='Anders!Pass123')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('confirmed_password', response.data)
        self.assertFalse(User.objects.filter(username='new.user@example.com').exists())

    def test_register_weak_password(self):
        """Django's password validators reject a weak password."""
        response = self.register(password='1234', confirmed_password='1234')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('password', response.data)

    def test_register_missing_fields(self):
        """All three fields are required."""
        response = self.client.post(self.url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        for field in ['email', 'password', 'confirmed_password']:
            self.assertIn(field, response.data)

    def test_register_invalid_email(self):
        """The email must have a valid format."""
        response = self.register(email='no-email')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', response.data)
