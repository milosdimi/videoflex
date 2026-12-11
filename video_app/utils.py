"""Helpers for FFmpeg commands, HLS paths, file cleanup and the cache."""
import shutil
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.core.files.storage import default_storage
from django.http import FileResponse, Http404

from .api.serializers import VideoSerializer
from .models import Video

RESOLUTIONS = {'480p': 480, '720p': 720, '1080p': 1080}
VIDEO_LIST_CACHE_KEY = 'video_list'
VIDEO_LIST_CACHE_TIMEOUT = 60 * 15


def hls_dir(video_id, resolution=None):
    """Folder with the HLS files of a video (optionally one resolution)."""
    folder = Path(settings.MEDIA_ROOT) / 'hls' / str(video_id)
    return folder / resolution if resolution else folder


def thumbnail_name(video_id):
    """Path of a generated thumbnail, relative to MEDIA_ROOT."""
    return f'thumbnails/{video_id}.jpg'


def build_thumbnail_command(source, target):
    """FFmpeg command: save the frame after 1 second as JPEG."""
    return [
        'ffmpeg', '-y', '-ss', '1', '-i', str(source),
        '-frames:v', '1', '-q:v', '2', str(target),
    ]


def build_hls_command(source, output_dir, height):
    """FFmpeg command: convert to HLS (index.m3u8 + 000.ts, 001.ts ...)."""
    return [
        'ffmpeg', '-y', '-i', str(source),
        '-vf', f'scale=-2:{height}',
        '-c:v', 'libx264', '-crf', '23', '-preset', 'veryfast',
        '-force_key_frames', 'expr:gte(t,n_forced*6)',
        '-c:a', 'aac', '-b:a', '128k',
        '-f', 'hls', '-hls_time', '6', '-hls_playlist_type', 'vod',
        '-hls_segment_filename', str(output_dir / '%03d.ts'),
        str(output_dir / 'index.m3u8'),
    ]


def delete_hls_files(video_id):
    """Delete the HLS folder of a video (all resolutions)."""
    shutil.rmtree(hls_dir(video_id), ignore_errors=True)


def delete_video_files(video):
    """Delete original, thumbnail and HLS folder of a video."""
    if video.video_file:
        video.video_file.delete(save=False)
    if video.thumbnail:
        video.thumbnail.delete(save=False)
    delete_hls_files(video.id)


def replaced_files(old, new):
    """Names of stored files that the new version of a video no longer uses."""
    pairs = [(old.video_file, new.video_file), (old.thumbnail, new.thumbnail)]
    return [old_file.name for old_file, new_file in pairs if old_file and old_file.name != new_file.name]


def delete_files(names):
    """Delete files from the media storage."""
    for name in names:
        default_storage.delete(name)


def reset_conversion(video):
    """Hide a video until it is converted again; drop a generated thumbnail."""
    video.is_converted = False
    if video.thumbnail.name == thumbnail_name(video.pk):
        video.thumbnail = ''


def clear_video_list_cache():
    """Remove the cached video list, so the next request reloads it."""
    cache.delete(VIDEO_LIST_CACHE_KEY)


def hls_file_response(movie_id, resolution, filename, content_type):
    """Return an HLS file as response, or raise 404 if it does not exist."""
    if resolution not in RESOLUTIONS:
        raise Http404('Resolution not available.')
    path = hls_dir(movie_id, resolution) / filename
    if not path.is_file():
        raise Http404('Video or file not found.')
    return FileResponse(path.open('rb'), content_type=content_type)


def load_video_list():
    """All converted videos, newest first, as plain data for the cache."""
    videos = Video.objects.filter(is_converted=True)
    return [dict(item) for item in VideoSerializer(videos, many=True).data]
