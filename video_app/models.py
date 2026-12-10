"""Database models of the video app."""
from django.db import models


class Video(models.Model):
    """A movie; after upload it is converted to HLS in the background."""

    title = models.CharField(max_length=100)
    description = models.TextField()
    category = models.CharField(max_length=50)
    video_file = models.FileField(upload_to='videos/')
    thumbnail = models.FileField(
        upload_to='thumbnails/', blank=True,
        help_text='Optional. Without a file a frame of the video is used.',
    )
    is_converted = models.BooleanField(default=False, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        """Show the title in the admin."""
        return self.title
