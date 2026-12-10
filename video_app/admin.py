"""Admin configuration: videos are uploaded here."""
from django.contrib import admin
from import_export.admin import ImportExportModelAdmin

from .models import Video
from .resources import VideoResource


@admin.register(Video)
class VideoAdmin(ImportExportModelAdmin):
    """List, search, upload and export / import videos."""

    resource_classes = [VideoResource]
    list_display = ['title', 'category', 'is_converted', 'created_at']
    list_filter = ['category', 'is_converted']
    search_fields = ['title', 'description']
    readonly_fields = ['is_converted', 'created_at']
