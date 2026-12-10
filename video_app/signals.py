"""Signals: start the conversion after upload, clean up after delete."""
import django_rq
from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import Video
from .tasks import convert_video
from .utils import clear_video_list_cache, delete_video_files

CONVERT_TIMEOUT = 60 * 60


@receiver(post_save, sender=Video)
def video_post_save(sender, instance, created, **kwargs):
    """Queue the conversion of a new video; refresh the cached list."""
    clear_video_list_cache()
    if created:
        transaction.on_commit(
            lambda: django_rq.enqueue(convert_video, instance.id, job_timeout=CONVERT_TIMEOUT)
        )


@receiver(post_delete, sender=Video)
def video_post_delete(sender, instance, **kwargs):
    """Delete all files of the video and refresh the cached list."""
    delete_video_files(instance)
    clear_video_list_cache()
