"""Serializers of the auth app."""
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

GENERIC_ERROR = 'Please check your input and try again.'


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
            raise serializers.ValidationError({'confirmed_password': 'Passwords do not match.'})
        if User.objects.filter(username=attrs['email']).exists():
            raise serializers.ValidationError(GENERIC_ERROR)
        self.check_password_strength(attrs['password'], attrs['email'])
        return attrs

    def check_password_strength(self, password, email):
        """Run Django's password validators (length, common, numeric...)."""
        try:
            validate_password(password, user=User(username=email, email=email))
        except DjangoValidationError as error:
            raise serializers.ValidationError({'password': list(error.messages)})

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
