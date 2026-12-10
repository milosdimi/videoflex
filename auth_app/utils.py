"""Helpers for auth cookies, activation / reset links and HTML emails."""
from email.message import MIMEPart
from pathlib import Path
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth.models import User
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework_simplejwt.settings import api_settings

LOGO_PATH = Path(__file__).resolve().parent / 'assets' / 'logo.png'
COOKIE_LIFETIMES = {
    'access_token': api_settings.ACCESS_TOKEN_LIFETIME,
    'refresh_token': api_settings.REFRESH_TOKEN_LIFETIME,
}


def set_auth_cookie(response, name, value):
    """Store a token as HttpOnly cookie on the response."""
    response.set_cookie(
        name,
        str(value),
        max_age=int(COOKIE_LIFETIMES[name].total_seconds()),
        httponly=True,
        secure=settings.JWT_COOKIE_SECURE,
        samesite=settings.JWT_COOKIE_SAMESITE,
    )


def delete_auth_cookies(response):
    """Remove both auth cookies from the browser."""
    for name in COOKIE_LIFETIMES:
        response.delete_cookie(name, samesite=settings.JWT_COOKIE_SAMESITE)


def encode_uid(user):
    """Return the user id as base64 string for links."""
    return urlsafe_base64_encode(force_bytes(user.pk))


def get_user_from_uid(uidb64):
    """Return the user for a base64 id, or None if it is invalid."""
    try:
        user_id = force_str(urlsafe_base64_decode(uidb64))
        return User.objects.get(pk=user_id)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        return None


def build_frontend_link(page, uidb64, token):
    """Build a link to a frontend auth page with uid and token."""
    query = urlencode({'uid': uidb64, 'token': token})
    return f'{settings.FRONTEND_URL}/pages/auth/{page}?{query}'


def create_logo_part():
    """Return the Videoflix logo as inline image (cid:logo)."""
    logo = MIMEPart()
    logo.set_content(
        LOGO_PATH.read_bytes(), maintype='image', subtype='png',
        disposition='inline', filename='logo.png', cid='<logo>',
    )
    return logo


def send_html_email(subject, recipient, template_name, context):
    """Send an email with text and HTML version plus the inline logo."""
    template = f'auth_app/emails/{template_name}'
    text_body = render_to_string(f'{template}.txt', context)
    message = EmailMultiAlternatives(subject, text_body, to=[recipient])
    message.attach_alternative(render_to_string(f'{template}.html', context), 'text/html')
    message.attach(create_logo_part())
    message.send()
