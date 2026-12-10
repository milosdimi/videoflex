"""Shared helpers for the tests of all apps."""
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import override_settings
from rest_framework.test import APITestCase

PASSWORD = 'Sicher!Pass123'
FAST_HASHERS = [
    'django.contrib.auth.hashers.MD5PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2PasswordHasher',
]


def create_user(email='user@example.com', password=PASSWORD, is_active=True):
    """Create a user whose username is the email address."""
    return User.objects.create_user(
        username=email, email=email, password=password, is_active=is_active,
    )


def run_job_now(func, *args, **kwargs):
    """Replacement for django_rq.enqueue: run the job directly."""
    return func(*args, **kwargs)


@override_settings(PASSWORD_HASHERS=FAST_HASHERS)
class BaseAPITestCase(APITestCase):
    """Test case with fast hashing; RQ jobs run without Redis."""

    def setUp(self):
        """Run every queued job immediately in the test process."""
        enqueue_patch = patch('django_rq.enqueue', side_effect=run_job_now)
        self.enqueue_mock = enqueue_patch.start()
        self.addCleanup(enqueue_patch.stop)
