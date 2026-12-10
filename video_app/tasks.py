"""Background jobs (Django RQ): thumbnail and HLS conversion with FFmpeg."""
import subprocess
from pathlib import Path

from django.conf import settings

from .models import Video
from .utils import (
    RESOLUTIONS, build_hls_command, build_thumbnail_command,
    clear_video_list_cache, hls_dir, thumbnail_name,
)


def run_ffmpeg(command):
    """Run FFmpeg; a failure raises an error, so RQ marks the job failed."""
    subprocess.run(command, capture_output=True, check=True)


def create_thumbnail(video):
    """Save a frame of the video as thumbnail; return its media path."""
    name = thumbnail_name(video.id)
    target = Path(settings.MEDIA_ROOT) / name
    target.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(build_thumbnail_command(video.video_file.path, target))
    return name


def convert_to_hls(video):
    """Create the HLS files for every resolution (480p, 720p, 1080p)."""
    for resolution, height in RESOLUTIONS.items():
        output_dir = hls_dir(video.id, resolution)
        output_dir.mkdir(parents=True, exist_ok=True)
        run_ffmpeg(build_hls_command(video.video_file.path, output_dir, height))


def convert_video(video_id):
    """Job: thumbnail (if none was uploaded) + HLS, then mark as converted."""
    video = Video.objects.get(pk=video_id)
    thumbnail = video.thumbnail.name or create_thumbnail(video)
    convert_to_hls(video)
    Video.objects.filter(pk=video_id).update(thumbnail=thumbnail, is_converted=True)
    clear_video_list_cache()
