"""
Django admin configuration for the documents app.
"""

from django.contrib import admin
from .models import Contract


@admin.register(Contract)
class ContractAdmin(admin.ModelAdmin):
    """Admin interface for Contract model."""

    list_display = (
        'document_name',
        'document_type',
        'status',
        'start_date',
        'end_date',
        'upload_date',
    )
    list_filter = ('status', 'document_type', 'upload_date')
    search_fields = ('document_name', 'counterparty_name', 'jurisdiction')
    list_per_page = 25
    ordering = ('-upload_date',)

    readonly_fields = ('upload_date',)

    fieldsets = (
        ('Document Info', {
            'fields': ('document_name', 'document_type', 'status'),
        }),
        ('Dates', {
            'fields': ('start_date', 'end_date'),
        }),
        ('Details', {
            'fields': ('counterparty_name', 'jurisdiction', 'notice_period'),
        }),
        ('Metadata', {
            'fields': ('upload_date',),
            'classes': ('collapse',),
        }),
    )
