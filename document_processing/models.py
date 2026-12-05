from django.conf import settings
from django.db import models

from finance.models import Decompte
from projects.models import Project, Tender
from finance.validators import validate_pdf


def document_upload_path(instance, filename):
    # Storage generates UUID-based names; never reuse a user-supplied path.
    from uuid import uuid4

    return f'documents/incoming/{uuid4().hex}.pdf'


class DocumentRecord(models.Model):
    TYPE_UNKNOWN = 'unknown'
    TYPE_INVOICE = 'invoice'
    TYPE_DECOMPTE = 'decompte'
    TYPE_TENDER = 'tender'
    DOCUMENT_TYPES = [
        (TYPE_UNKNOWN, 'À identifier'),
        (TYPE_INVOICE, 'Facture'),
        (TYPE_DECOMPTE, 'Décompte'),
        (TYPE_TENDER, 'Document de marché'),
    ]

    STATUS_PENDING = 'pending'
    STATUS_PROCESSING = 'processing'
    STATUS_COMPLETED = 'completed'
    STATUS_ERROR = 'error'
    PROCESSING_STATUSES = [
        (STATUS_PENDING, 'En attente'),
        (STATUS_PROCESSING, 'En cours'),
        (STATUS_COMPLETED, 'Extraction terminée'),
        (STATUS_ERROR, 'Erreur de traitement'),
    ]

    REVIEW_PENDING = 'pending'
    REVIEW_APPROVED = 'approved'
    REVIEW_CORRECTION = 'correction_required'
    REVIEW_STATUSES = [
        (REVIEW_PENDING, 'Validation humaine requise'),
        (REVIEW_APPROVED, 'Validé'),
        (REVIEW_CORRECTION, 'À corriger'),
    ]

    file = models.FileField(
        upload_to=document_upload_path,
        validators=[validate_pdf],
        unique=True,
        max_length=300,
    )
    document_type = models.CharField(
        max_length=20, choices=DOCUMENT_TYPES, default=TYPE_UNKNOWN
    )
    project = models.ForeignKey(
        Project, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='documents',
    )
    tender = models.ForeignKey(
        Tender, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='documents',
    )
    decompte = models.ForeignKey(
        Decompte, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='documents',
    )
    processing_status = models.CharField(
        max_length=20, choices=PROCESSING_STATUSES, default=STATUS_PENDING
    )
    review_status = models.CharField(
        max_length=24, choices=REVIEW_STATUSES, default=REVIEW_PENDING
    )
    extracted_data = models.JSONField(default=dict, blank=True)
    reviewed_data = models.JSONField(null=True, blank=True)
    source_etag = models.CharField(max_length=128, blank=True)
    processing_attempts = models.PositiveSmallIntegerField(default=0)
    error_code = models.CharField(max_length=80, blank=True)
    error_message = models.CharField(max_length=240, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='uploaded_documents',
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='reviewed_documents',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Document à analyser'
        verbose_name_plural = 'Documents à analyser'

    def __str__(self):
        return f'{self.get_document_type_display()} — {self.file.name}'

    @property
    def data_for_display(self):
        return self.reviewed_data if self.reviewed_data is not None else self.extracted_data
