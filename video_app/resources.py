"""django-import-export: export videos and update them from CSV / Excel."""
from import_export import fields, resources

from .models import Video


class VideoResource(resources.ModelResource):
    """Columns for export; an import only updates existing videos.

    Files cannot be imported, so new rows (without video file) are skipped.
    is_converted and created_at are only exported, never changed by an import.
    """

    is_converted = fields.Field(attribute='is_converted', column_name='is_converted', readonly=True)
    created_at = fields.Field(attribute='created_at', column_name='created_at', readonly=True)

    class Meta:
        model = Video
        fields = ['id', 'title', 'description', 'category', 'is_converted', 'created_at']
        import_id_fields = ['id']
        skip_unchanged = True
        report_skipped = True

    def skip_row(self, instance, original, row, import_validation_errors=None):
        """Skip rows of videos that do not exist (no file to convert)."""
        if not original.pk:
            return True
        return super().skip_row(instance, original, row, import_validation_errors)
