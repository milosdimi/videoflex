"""Test helpers for the video app: temp media folder and fake FFmpeg."""
import shutil
import tempfile
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from auth_app.tests.helpers import BaseAPITestCase
from video_app.models import Video


def create_video(**changes):
    """Create a video with a small fake file; changes override defaults."""
    data = {
        'title': 'Rotterdam Bridge',
        'description': 'Erasmus bridge in Rotterdam',
        'category': 'Documentary',
        'video_file': SimpleUploadedFile('movie.mp4', b'fake-video', 'video/mp4'),
    }
    data.update(changes)
    return Video.objects.create(**data)


class VideoTestCase(BaseAPITestCase):
    """Uploads go to a temp folder; FFmpeg is replaced by a mock."""

    def setUp(self):
        """Use a fresh MEDIA_ROOT and a fake subprocess.run for FFmpeg."""
        super().setUp()
        self.media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media_root, ignore_errors=True)
        self.enterContext(override_settings(MEDIA_ROOT=self.media_root))
        self.ffmpeg_mock = self.enterContext(patch('video_app.tasks.subprocess.run'))
