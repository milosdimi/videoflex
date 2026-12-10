"""Serializers of the video app."""
from rest_framework import serializers

from video_app.models import Video


class VideoSerializer(serializers.ModelSerializer):
    """Video for the dashboard; thumbnail_url is the media path here."""

    thumbnail_url = serializers.SerializerMethodField()

    class Meta:
        model = Video
        fields = ['id', 'created_at', 'title', 'description', 'thumbnail_url', 'category']

    def get_thumbnail_url(self, video):
        """Return the thumbnail path (the view makes it a full URL)."""
        return video.thumbnail.url if video.thumbnail else None
