"""Signals: convert new or replaced videos, clean up old and deleted files."""
import django_rq
from django.db import transaction
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .models import Video
from .tasks import convert_video
from .utils import (
    clear_video_list_cache, delete_files, delete_hls_files, delete_video_files,
    replaced_files, reset_conversion,
)

CONVERT_TIMEOUT = 60 * 60


def after_save(video_id, old_files, convert):
    """Delete replaced files; convert a new or replaced video file."""
    delete_files(old_files)
    if convert:
        delete_hls_files(video_id)
        django_rq.enqueue(convert_video, video_id, job_timeout=CONVERT_TIMEOUT)


@receiver(pre_save, sender=Video)
def video_pre_save(sender, instance, **kwargs):
    """Compare with the stored version: a new video file is converted again."""
    old = Video.objects.filter(pk=instance.pk).first() if instance.pk else None
    instance.video_replaced = bool(old) and old.video_file.name != instance.video_file.name
    if instance.video_replaced:
        reset_conversion(instance)
    instance.old_files = replaced_files(old, instance) if old else []


@receiver(post_save, sender=Video)
def video_post_save(sender, instance, created, **kwargs):
    """After the commit: clean up and convert; refresh the cached list."""
    clear_video_list_cache()
    old_files, convert = instance.old_files, created or instance.video_replaced
    transaction.on_commit(lambda: after_save(instance.id, old_files, convert))


@receiver(post_delete, sender=Video)
def video_post_delete(sender, instance, **kwargs):
    """Delete all files of the video and refresh the cached list."""
    delete_video_files(instance)
    clear_video_list_cache()
