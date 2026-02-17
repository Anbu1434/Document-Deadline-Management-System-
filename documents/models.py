"""
Document models for the contract/document analysis application.
"""

from django.db import models


class Contract(models.Model):
    """
    Represents an analyzed document with extracted metadata.

    Stores the extracted fields from uploaded documents including
    dates, parties, jurisdiction, and computed status.
    """

    class Status(models.TextChoices):
        ACTIVE = 'Active', 'Active'
        EXPIRING_SOON = 'Expiring Soon', 'Expiring Soon'
        EXPIRED = 'Expired', 'Expired'
        NOT_STARTED = 'Not Started', 'Not Started'
        UNKNOWN = 'Unknown', 'Unknown'

    document_name = models.CharField(max_length=255, db_index=True)
    document_type = models.CharField(max_length=100, db_index=True)

    # CharField for dates: the extractor returns human-readable strings like "15 Oct 2026"
    start_date = models.CharField(max_length=100, blank=True, default='')
    end_date = models.CharField(max_length=100, blank=True, default='')

    counterparty_name = models.CharField(max_length=255, blank=True, default='')
    jurisdiction = models.CharField(max_length=255, blank=True, default='')
    notice_period = models.CharField(max_length=100, blank=True, default='')

    status = models.CharField(
        max_length=50,
        choices=Status.choices,
        default=Status.UNKNOWN,
        db_index=True,
    )
    upload_date = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-upload_date']
        verbose_name = 'Contract'
        verbose_name_plural = 'Contracts'
        indexes = [
            models.Index(fields=['status', 'upload_date'], name='idx_status_upload'),
            models.Index(fields=['document_type', 'status'], name='idx_type_status'),
        ]

    def __str__(self):
        return f"{self.document_name} ({self.status})"

    def __repr__(self):
        return f"<Contract id={self.pk} name='{self.document_name}' status='{self.status}'>"
