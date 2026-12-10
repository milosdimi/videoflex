"""Views of the auth app."""
import django_rq
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from auth_app.tasks import send_activation_email, send_password_reset_email
from auth_app.tokens import account_activation_token
from auth_app.utils import (
    build_frontend_link, delete_auth_cookies, encode_uid, get_user_from_uid,
    set_auth_cookie,
)

from .serializers import (
    LoginSerializer, PasswordConfirmSerializer, PasswordResetSerializer,
    RegistrationSerializer,
)

REFRESH_MISSING = {'detail': 'Refresh token missing.'}


class PublicAPIView(APIView):
    """Base view without login; auth errors still answer with 401."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get_authenticate_header(self, request):
        """Send a WWW-Authenticate header so DRF keeps the status 401."""
        return 'Bearer realm="api"'


class RegistrationView(PublicAPIView):
    """POST /api/register/ – create an inactive user and send the mail."""

    def post(self, request):
        """Save the user and queue the activation email."""
        serializer = RegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        token = account_activation_token.make_token(user)
        link = build_frontend_link('activate.html', encode_uid(user), token)
        django_rq.enqueue(send_activation_email, user.email, link)
        return Response(
            {'user': {'id': user.id, 'email': user.email}, 'token': token},
            status=status.HTTP_201_CREATED,
        )


class ActivationView(PublicAPIView):
    """GET /api/activate/<uidb64>/<token>/ – activate the account."""

    def get(self, request, uidb64, token):
        """Set the user active if uid and token are valid."""
        user = get_user_from_uid(uidb64)
        if user is None or not account_activation_token.check_token(user, token):
            return Response(
                {'message': 'Activation failed.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user.is_active = True
        user.save(update_fields=['is_active'])
        return Response({'message': 'Account successfully activated.'})


class LoginView(PublicAPIView):
    """POST /api/login/ – log in and set the JWT cookies."""

    def post(self, request):
        """Check the credentials and send access and refresh cookies."""
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']
        refresh = RefreshToken.for_user(user)
        response = Response({
            'detail': 'Login successful',
            'user': {'id': user.id, 'username': user.username},
        })
        set_auth_cookie(response, 'access_token', refresh.access_token)
        set_auth_cookie(response, 'refresh_token', refresh)
        return response


class LogoutView(PublicAPIView):
    """POST /api/logout/ – blacklist the refresh token, delete cookies."""

    def post(self, request):
        """Invalidate the refresh token and remove both cookies."""
        raw_refresh = request.COOKIES.get('refresh_token')
        if not raw_refresh:
            return Response(REFRESH_MISSING, status=status.HTTP_400_BAD_REQUEST)
        try:
            RefreshToken(raw_refresh).blacklist()
        except TokenError:
            pass
        response = Response({
            'detail': 'Logout successful! All tokens will be deleted. Refresh token is now invalid.'
        })
        delete_auth_cookies(response)
        return response


class TokenRefreshView(PublicAPIView):
    """POST /api/token/refresh/ – new access cookie from refresh cookie."""

    def post(self, request):
        """Create a new access token if the refresh cookie is valid."""
        raw_refresh = request.COOKIES.get('refresh_token')
        if not raw_refresh:
            return Response(REFRESH_MISSING, status=status.HTTP_400_BAD_REQUEST)
        try:
            access = RefreshToken(raw_refresh).access_token
        except TokenError:
            raise InvalidToken('Refresh token is invalid or expired.')
        response = Response({'detail': 'Token refreshed', 'access': str(access)})
        set_auth_cookie(response, 'access_token', access)
        return response


class PasswordResetView(PublicAPIView):
    """POST /api/password_reset/ – send a reset link if the user exists."""

    def post(self, request):
        """Always answer the same, so nobody learns if an account exists."""
        serializer = PasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email']
        user = User.objects.filter(username=email, is_active=True).first()
        if user:
            self.queue_reset_email(user)
        return Response({'detail': 'An email has been sent to reset your password.'})

    def queue_reset_email(self, user):
        """Create the reset link and send the mail in the background."""
        token = default_token_generator.make_token(user)
        link = build_frontend_link('confirm_password.html', encode_uid(user), token)
        django_rq.enqueue(send_password_reset_email, user.email, link)


class PasswordConfirmView(PublicAPIView):
    """POST /api/password_confirm/<uidb64>/<token>/ – set a new password."""

    def post(self, request, uidb64, token):
        """Check the link, then validate and save the new password."""
        user = get_user_from_uid(uidb64)
        if user is None or not default_token_generator.check_token(user, token):
            return Response(
                {'detail': 'The reset link is invalid or has expired.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = PasswordConfirmSerializer(data=request.data, context={'user': user})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({'detail': 'Your Password has been successfully reset.'})
