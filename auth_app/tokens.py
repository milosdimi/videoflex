"""Token generator for the account activation link."""
from django.contrib.auth.tokens import PasswordResetTokenGenerator


class AccountActivationTokenGenerator(PasswordResetTokenGenerator):
    """Activation token that becomes invalid once the account is active."""

    def _make_hash_value(self, user, timestamp):
        """Add the active state, so a used link cannot be used again."""
        return f'{user.pk}{timestamp}{user.is_active}'


account_activation_token = AccountActivationTokenGenerator()
