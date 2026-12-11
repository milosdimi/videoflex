"""Tests for GET /api/video/ and the HLS playlist / segment endpoints."""
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken

from auth_app.tests.helpers import create_user
from video_app.models import Video
from video_app.utils import hls_dir

from .helpers import VideoTestCase, create_video


def create_converted_video(**changes):
    """Create a video that is ready to play (with thumbnail)."""
    thumbnail = SimpleUploadedFile('thumb.jpg', b'img', 'image/jpeg')
    return create_video(is_converted=True, thumbnail=thumbnail, **changes)


class VideoListTests(VideoTestCase):
    """GET /api/video/ returns all playable videos."""

    url = reverse('video-list')

    def setUp(self):
        """Log in a user."""
        super().setUp()
        self.user = create_user()
        self.client.force_authenticate(self.user)

    def test_list_returns_fields_with_full_thumbnail_url(self):
        """Each video has the fields of the docs and an absolute URL."""
        video = create_converted_video()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        item = response.data[0]
        self.assertEqual(
            list(item), ['id', 'created_at', 'title', 'description', 'thumbnail_url', 'category'],
        )
        self.assertEqual(item['id'], video.id)
        self.assertTrue(item['thumbnail_url'].startswith('http://testserver/media/thumbnails/'))

    def test_https_thumbnail_url_behind_cloudflare(self):
        """Behind Cloudflare (Cf-Visitor header) the thumbnail URL uses https."""
        create_converted_video()
        response = self.client.get(self.url, HTTP_HOST='testserver', HTTP_CF_VISITOR='{"scheme":"https"}')
        self.assertTrue(response.data[0]['thumbnail_url'].startswith('https://testserver/media/thumbnails/'))

    def test_list_newest_first(self):
        """Videos are sorted by creation date, newest first."""
        old = create_converted_video(title='Old')
        Video.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=1))
        new = create_converted_video(title='New')
        response = self.client.get(self.url)
        self.assertEqual([item['id'] for item in response.data], [new.id, old.id])

    def test_list_hides_unconverted_videos(self):
        """A video that is still converting is not listed."""
        create_video(title='Converting')
        response = self.client.get(self.url)
        self.assertEqual(response.data, [])

    def test_list_without_thumbnail(self):
        """A missing thumbnail is returned as null."""
        create_video(is_converted=True)
        response = self.client.get(self.url)
        self.assertIsNone(response.data[0]['thumbnail_url'])

    def test_list_is_cached(self):
        """The second request is answered from the cache (no SQL)."""
        create_converted_video()
        self.client.get(self.url)
        with self.assertNumQueries(0):
            response = self.client.get(self.url)
        self.assertEqual(len(response.data), 1)

    def test_list_requires_login(self):
        """Without login the answer is 401."""
        self.client.force_authenticate(None)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class CookieAuthenticationTests(VideoTestCase):
    """Protected endpoints read the JWT from the access_token cookie."""

    url = reverse('video-list')

    def test_valid_access_cookie(self):
        """A valid access token cookie logs the user in."""
        user = create_user()
        self.client.cookies['access_token'] = str(RefreshToken.for_user(user).access_token)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_invalid_access_cookie(self):
        """A broken access token gives 401."""
        self.client.cookies['access_token'] = 'invalid-token'
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class HLSTests(VideoTestCase):
    """Playlist and segments of a converted video."""

    def setUp(self):
        """Log in and create fake HLS files for video 1 in 720p."""
        super().setUp()
        self.client.force_authenticate(create_user())
        folder = hls_dir(1, '720p')
        folder.mkdir(parents=True)
        (folder / 'index.m3u8').write_text('#EXTM3U\n000.ts\n')
        (folder / '000.ts').write_bytes(b'segment-data')

    def get_file(self, name, *args):
        """Request a playlist or segment URL and read the content."""
        response = self.client.get(reverse(name, args=args))
        content = b''.join(response.streaming_content) if response.status_code == 200 else b''
        return response, content

    def test_playlist(self):
        """The playlist is sent with the HLS content type."""
        response, content = self.get_file('video-playlist', 1, '720p')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'application/vnd.apple.mpegurl')
        self.assertEqual(content, b'#EXTM3U\n000.ts\n')

    def test_segment(self):
        """A segment is sent as video/MP2T."""
        response, content = self.get_file('video-segment', 1, '720p', '000.ts')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'video/MP2T')
        self.assertEqual(content, b'segment-data')

    def test_segment_with_trailing_slash(self):
        """The URL from the docs (with slash) works as well."""
        response = self.client.get('/api/video/1/720p/000.ts/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_unknown_video_or_segment(self):
        """Missing video, playlist or segment gives 404."""
        for name, args in [('video-playlist', (99, '720p')), ('video-segment', (1, '720p', '999.ts'))]:
            response, _ = self.get_file(name, *args)
            self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_unknown_resolution(self):
        """Only 480p, 720p and 1080p are allowed."""
        response, _ = self.get_file('video-playlist', 1, '4k')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_hls_requires_login(self):
        """Playlist and segments are protected (401)."""
        self.client.force_authenticate(None)
        response, _ = self.get_file('video-playlist', 1, '720p')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
