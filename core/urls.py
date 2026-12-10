"""Root URL configuration of the Videoflix backend."""
from django.conf import settings
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('auth_app.api.urls')),
    path('api/', include('video_app.api.urls')),
]

# The debug toolbar is only installed locally (DEBUG=True, not in tests).
urlpatterns += [path('__debug__/', include('debug_toolbar.urls'))] if settings.ENABLE_DEBUG_TOOLBAR else []
