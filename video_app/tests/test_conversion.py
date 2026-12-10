"""Tests for the signals and the FFmpeg background job."""
import subprocess
from pathlib import Path

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile

from video_app.models import Video
from video_app.tasks import convert_video
from video_app.utils import VIDEO_LIST_CACHE_KEY, build_hls_command, hls_dir

from .helpers import VideoTestCase, create_video


class SignalTests(VideoTestCase):
    """post_save queues the conversion, post_delete removes the files."""

    def test_new_video_queues_conversion_after_commit(self):
        """A new video starts the conversion job once it is saved."""
        with self.captureOnCommitCallbacks(execute=True):
            video = create_video()
        self.enqueue_mock.assert_called_once_with(
            convert_video, video.id, job_timeout=3600,
        )

    def test_editing_video_does_not_convert_again(self):
        """Changing the title does not start a new conversion."""
        video = create_video()
        with self.captureOnCommitCallbacks(execute=True):
            video.title = 'New title'
            video.save()
        self.enqueue_mock.assert_not_called()

    def test_saving_video_clears_list_cache(self):
        """The cached video list is removed after a change."""
        cache.set(VIDEO_LIST_CACHE_KEY, ['old'])
        create_video()
        self.assertIsNone(cache.get(VIDEO_LIST_CACHE_KEY))

    def test_delete_removes_all_files(self):
        """Original, thumbnail and HLS folder are deleted."""
        video = create_video(thumbnail=SimpleUploadedFile('thumb.jpg', b'img'))
        hls_dir(video.id, '480p').mkdir(parents=True)
        files = [Path(video.video_file.path), Path(video.thumbnail.path), hls_dir(video.id)]
        video.delete()
        for path in files:
            self.assertFalse(path.exists())

    def test_str_returns_title(self):
        """The admin shows the title."""
        self.assertEqual(str(create_video(title='My movie')), 'My movie')


class ConvertVideoTests(VideoTestCase):
    """The job creates thumbnail and HLS files with FFmpeg."""

    def test_convert_creates_thumbnail_and_three_resolutions(self):
        """FFmpeg runs once for the thumbnail and once per resolution."""
        video = create_video()
        convert_video(video.id)
        self.assertEqual(self.ffmpeg_mock.call_count, 4)
        video.refresh_from_db()
        self.assertTrue(video.is_converted)
        self.assertEqual(video.thumbnail.name, f'thumbnails/{video.id}.jpg')
        for resolution in ['480p', '720p', '1080p']:
            self.assertTrue(hls_dir(video.id, resolution).is_dir())

    def test_convert_keeps_uploaded_thumbnail(self):
        """An uploaded thumbnail is not replaced by a video frame."""
        video = create_video(thumbnail=SimpleUploadedFile('own.jpg', b'img'))
        convert_video(video.id)
        self.assertEqual(self.ffmpeg_mock.call_count, 3)
        video.refresh_from_db()
        self.assertEqual(video.thumbnail.name, 'thumbnails/own.jpg')

    def test_convert_failure_keeps_video_unconverted(self):
        """If FFmpeg fails the job fails and the video stays hidden."""
        self.ffmpeg_mock.side_effect = subprocess.CalledProcessError(1, 'ffmpeg')
        video = create_video()
        with self.assertRaises(subprocess.CalledProcessError):
            convert_video(video.id)
        self.assertFalse(Video.objects.get(pk=video.id).is_converted)

    def test_convert_clears_list_cache(self):
        """After the conversion the video list is loaded fresh."""
        video = create_video()
        cache.set(VIDEO_LIST_CACHE_KEY, ['old'])
        convert_video(video.id)
        self.assertIsNone(cache.get(VIDEO_LIST_CACHE_KEY))

    def test_hls_command_scales_and_writes_playlist(self):
        """The HLS command keeps the aspect ratio and names the files."""
        command = build_hls_command('in.mp4', Path('out'), 720)
        self.assertIn('scale=-2:720', command)
        self.assertEqual(command[-1], str(Path('out') / 'index.m3u8'))
        self.assertIn(str(Path('out') / '%03d.ts'), command)
