"""Views of the auth app."""
import django_rq
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from auth_app.tasks import send_activation_email
from auth_app.tokens import account_activation_token
from auth_app.utils import build_frontend_link, encode_uid, get_user_from_uid

from .serializers import RegistrationSerializer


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
