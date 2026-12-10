"""Background jobs (Django RQ) of the auth app."""
from .utils import send_html_email


def send_activation_email(email, activation_link):
    """Send the 'Confirm your email' mail with the activation link."""
    context = {'email': email, 'link': activation_link}
    send_html_email('Confirm your email', email, 'activation', context)
