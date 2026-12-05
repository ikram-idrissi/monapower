from django.contrib import admin

from .models import DocumentRecord


@admin.register(DocumentRecord)
class DocumentRecordAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'document_type', 'processing_status', 'review_status', 'created_at'
    )
    list_filter = ('document_type', 'processing_status', 'review_status')
    search_fields = ('file',)
    readonly_fields = ('source_etag', 'processing_attempts', 'error_code', 'processed_at')
