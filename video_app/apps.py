"""App configuration of the video app."""
from django.apps import AppConfig


class VideoAppConfig(AppConfig):
    """Videos, HLS conversion and streaming."""

    name = 'video_app'

    def ready(self):
        """Register the signal handlers (post_save / post_delete)."""
        from . import signals  # noqa: F401
