"""URL routes of the auth app."""
from django.urls import path

from .views import (
    ActivationView, LoginView, LogoutView, PasswordConfirmView,
    PasswordResetView, RegistrationView, TokenRefreshView,
)

urlpatterns = [
    path('register/', RegistrationView.as_view(), name='register'),
    path('activate/<str:uidb64>/<str:token>/', ActivationView.as_view(), name='activate'),
    path('login/', LoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),
    path('password_reset/', PasswordResetView.as_view(), name='password-reset'),
    path(
        'password_confirm/<str:uidb64>/<str:token>/',
        PasswordConfirmView.as_view(), name='password-confirm',
    ),
]
