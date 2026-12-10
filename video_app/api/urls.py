"""URL routes of the video app."""
from django.urls import path, re_path

from .views import HLSPlaylistView, HLSSegmentView, VideoListView

urlpatterns = [
    path('video/', VideoListView.as_view(), name='video-list'),
    path(
        'video/<int:movie_id>/<str:resolution>/index.m3u8',
        HLSPlaylistView.as_view(), name='video-playlist',
    ),
    # The playlist links segments as "000.ts" (no slash); the docs use "000.ts/".
    # Both work; only names like 000.ts are allowed (no "../" paths).
    re_path(
        r'^video/(?P<movie_id>\d+)/(?P<resolution>[^/]+)/(?P<segment>\d+\.ts)/?$',
        HLSSegmentView.as_view(), name='video-segment',
    ),
]
