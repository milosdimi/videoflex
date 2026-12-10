"""Background jobs (Django RQ) of the auth app."""
from .utils import send_html_email


def send_activation_email(email, activation_link):
    """Send the 'Confirm your email' mail with the activation link."""
    context = {'email': email, 'link': activation_link}
    send_html_email('Confirm your email', email, 'activation', context)


def send_password_reset_email(email, reset_link):
    """Send the 'Reset your Password' mail with the reset link."""
    send_html_email('Reset your Password', email, 'password_reset', {'link': reset_link})
