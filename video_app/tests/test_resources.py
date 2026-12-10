"""Tests for the import / export of videos (django-import-export)."""
import tablib

from video_app.models import Video
from video_app.resources import VideoResource

from .helpers import VideoTestCase, create_video

HEADERS = ['id', 'title', 'description', 'category', 'is_converted', 'created_at']


def import_rows(*rows):
    """Import the given rows with the VideoResource (not a dry run)."""
    dataset = tablib.Dataset(*rows, headers=HEADERS)
    return VideoResource().import_data(dataset, dry_run=False)


class VideoResourceTests(VideoTestCase):
    """Export all columns, import only updates existing videos."""

    def test_export_contains_columns(self):
        """The export has one row per video with all columns."""
        video = create_video()
        dataset = VideoResource().export()
        self.assertEqual(dataset.headers, HEADERS)
        self.assertEqual(dataset[0][0], str(video.id))

    def test_import_updates_existing_video(self):
        """Title and category of an existing video can be changed."""
        video = create_video()
        result = import_rows([video.id, 'New title', 'Text', 'Drama', True, ''])
        self.assertFalse(result.has_errors())
        video.refresh_from_db()
        self.assertEqual((video.title, video.category), ('New title', 'Drama'))
        self.assertFalse(video.is_converted)

    def test_import_skips_new_videos(self):
        """A row without existing video is skipped (no file to convert)."""
        import_rows([999, 'Unknown', 'Text', 'Drama', True, ''])
        self.assertFalse(Video.objects.exists())
