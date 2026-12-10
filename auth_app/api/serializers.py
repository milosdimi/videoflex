"""Serializers of the auth app."""
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

GENERIC_ERROR = 'Please check your input and try again.'
PASSWORDS_DIFFER = 'Passwords do not match.'


def check_password_strength(password, user, field):
    """Run Django's password validators; errors belong to the given field."""
    try:
        validate_password(password, user=user)
    except DjangoValidationError as error:
        raise serializers.ValidationError({field: list(error.messages)})


class RegistrationSerializer(serializers.Serializer):
    """Validates the sign up data and creates an inactive user."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    confirmed_password = serializers.CharField(write_only=True)

    def validate_email(self, value):
        """Store the email in lower case to avoid duplicates."""
        return value.lower()

    def validate(self, attrs):
        """Check passwords and that the email is not registered yet."""
        if attrs['password'] != attrs['confirmed_password']:
            raise serializers.ValidationError({'confirmed_password': PASSWORDS_DIFFER})
        if User.objects.filter(username=attrs['email']).exists():
            raise serializers.ValidationError(GENERIC_ERROR)
        new_user = User(username=attrs['email'], email=attrs['email'])
        check_password_strength(attrs['password'], new_user, 'password')
        return attrs

    def create(self, validated_data):
        """Create the user; the account stays inactive until activation."""
        email = validated_data['email']
        return User.objects.create_user(
            username=email, email=email,
            password=validated_data['password'], is_active=False,
        )


class LoginSerializer(serializers.Serializer):
    """Checks email and password; inactive users cannot log in."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        """Authenticate the user; always answer with a generic error."""
        user = authenticate(username=attrs['email'].lower(), password=attrs['password'])
        if user is None:
            raise serializers.ValidationError(GENERIC_ERROR)
        attrs['user'] = user
        return attrs


class PasswordResetSerializer(serializers.Serializer):
    """Email address for the password reset mail."""

    email = serializers.EmailField()

    def validate_email(self, value):
        """Compare emails in lower case."""
        return value.lower()


class PasswordConfirmSerializer(serializers.Serializer):
    """New password for the user given in the context ('user')."""

    new_password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        """Both passwords must match and be strong enough."""
        if attrs['new_password'] != attrs['confirm_password']:
            raise serializers.ValidationError({'confirm_password': PASSWORDS_DIFFER})
        check_password_strength(attrs['new_password'], self.context['user'], 'new_password')
        return attrs

    def save(self):
        """Store the new password (hashed); the old one is replaced."""
        user = self.context['user']
        user.set_password(self.validated_data['new_password'])
        user.save(update_fields=['password'])
        return user
