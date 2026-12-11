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


class ReplaceFileTests(VideoTestCase):
    """A file replaced in the admin is deleted; a new video is converted again."""

    def setUp(self):
        """A converted video with generated thumbnail and HLS files."""
        super().setUp()
        self.video = create_video()
        convert_video(self.video.id)
        self.video.refresh_from_db()
        self.old_video_path = Path(self.video.video_file.path)
        Path(self.video.thumbnail.path).write_bytes(b'img')
        self.ffmpeg_mock.reset_mock()

    def replace_video_file(self, execute=True):
        """Save the video with a new file, like the admin does."""
        with self.captureOnCommitCallbacks(execute=execute):
            self.video.video_file = SimpleUploadedFile('new.mp4', b'new-video', 'video/mp4')
            self.video.save()

    def test_new_video_file_is_converted_again(self):
        """Old original and old HLS segments are removed, then FFmpeg runs again."""
        old_segment = hls_dir(self.video.id, '480p') / '099.ts'
        old_segment.write_bytes(b'old')
        self.replace_video_file()
        self.enqueue_mock.assert_called_with(convert_video, self.video.id, job_timeout=3600)
        self.assertFalse(self.old_video_path.exists())
        self.assertFalse(old_segment.exists())
        self.assertEqual(self.ffmpeg_mock.call_count, 4)
        self.assertTrue(Video.objects.get(pk=self.video.id).is_converted)

    def test_replaced_video_is_hidden_until_converted(self):
        """Until the job has run, the video is not in the list."""
        self.replace_video_file(execute=False)
        video = Video.objects.get(pk=self.video.id)
        self.assertFalse(video.is_converted)
        self.assertEqual(video.thumbnail.name, '')

    def test_uploaded_thumbnail_is_kept(self):
        """An own thumbnail stays when only the video file changes."""
        self.video.thumbnail = SimpleUploadedFile('own.jpg', b'img')
        self.video.save()
        self.replace_video_file()
        self.assertEqual(Video.objects.get(pk=self.video.id).thumbnail.name, 'thumbnails/own.jpg')
        self.assertEqual(self.ffmpeg_mock.call_count, 3)

    def test_new_thumbnail_deletes_old_one(self):
        """A replaced thumbnail is deleted without a new conversion."""
        old_thumbnail = Path(self.video.thumbnail.path)
        self.enqueue_mock.reset_mock()
        with self.captureOnCommitCallbacks(execute=True):
            self.video.thumbnail = SimpleUploadedFile('own.jpg', b'img')
            self.video.save()
        self.assertFalse(old_thumbnail.exists())
        self.enqueue_mock.assert_not_called()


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
