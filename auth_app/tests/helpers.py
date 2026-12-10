"""Shared helpers for the tests of all apps."""
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APITestCase

PASSWORD = 'Sicher!Pass123'
FAST_HASHERS = [
    'django.contrib.auth.hashers.MD5PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2PasswordHasher',
]
LOCAL_CACHE = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}


def create_user(email='user@example.com', password=PASSWORD, is_active=True):
    """Create a user whose username is the email address."""
    return User.objects.create_user(
        username=email, email=email, password=password, is_active=is_active,
    )


def run_job_now(func, *args, job_timeout=None, **kwargs):
    """Replacement for django_rq.enqueue: run the job directly.

    job_timeout is an RQ option, not an argument of the job itself.
    """
    return func(*args, **kwargs)


@override_settings(PASSWORD_HASHERS=FAST_HASHERS, CACHES=LOCAL_CACHE)
class BaseAPITestCase(APITestCase):
    """Test case with fast hashing; RQ jobs and cache run without Redis."""

    def setUp(self):
        """Run every queued job immediately; start with an empty cache."""
        enqueue_patch = patch('django_rq.enqueue', side_effect=run_job_now)
        self.enqueue_mock = enqueue_patch.start()
        self.addCleanup(enqueue_patch.stop)
        cache.clear()
