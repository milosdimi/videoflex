"""Views of the video app (login required for all of them)."""
from django.core.cache import cache
from rest_framework.response import Response
from rest_framework.views import APIView

from video_app.utils import (
    VIDEO_LIST_CACHE_KEY, VIDEO_LIST_CACHE_TIMEOUT, hls_file_response,
    load_video_list,
)


class VideoListView(APIView):
    """GET /api/video/ – list of all videos (cached in Redis)."""

    def get(self, request):
        """Load the list from the cache and add full thumbnail URLs."""
        videos = cache.get_or_set(VIDEO_LIST_CACHE_KEY, load_video_list, VIDEO_LIST_CACHE_TIMEOUT)
        for video in videos:
            if video['thumbnail_url']:
                video['thumbnail_url'] = request.build_absolute_uri(video['thumbnail_url'])
        return Response(videos)


class HLSPlaylistView(APIView):
    """GET /api/video/<movie_id>/<resolution>/index.m3u8 – HLS playlist."""

    def get(self, request, movie_id, resolution):
        """Send the playlist of the chosen resolution."""
        return hls_file_response(movie_id, resolution, 'index.m3u8', 'application/vnd.apple.mpegurl')


class HLSSegmentView(APIView):
    """GET /api/video/<movie_id>/<resolution>/<segment>/ – one .ts part."""

    def get(self, request, movie_id, resolution, segment):
        """Send one video segment (e.g. 000.ts)."""
        return hls_file_response(movie_id, resolution, segment, 'video/MP2T')
