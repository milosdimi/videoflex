"""Admin configuration: videos are uploaded here."""
from django.contrib import admin

from .models import Video


@admin.register(Video)
class VideoAdmin(admin.ModelAdmin):
    """List, search and upload videos."""

    list_display = ['title', 'category', 'is_converted', 'created_at']
    list_filter = ['category', 'is_converted']
    search_fields = ['title', 'description']
    readonly_fields = ['is_converted', 'created_at']
