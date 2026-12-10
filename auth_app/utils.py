"""Helpers for activation / reset links and HTML emails."""
from email.message import MIMEPart
from pathlib import Path
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth.models import User
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

LOGO_PATH = Path(__file__).resolve().parent / 'assets' / 'logo.png'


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
