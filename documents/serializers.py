"""
Serializers for the documents API.
"""

from rest_framework import serializers
from .models import Contract


class ContractSerializer(serializers.ModelSerializer):
    """Serializer for Contract model with read-only computed fields."""

    days_remaining = serializers.SerializerMethodField()

    class Meta:
        model = Contract
        fields = [
            'id',
            'document_name',
            'document_type',
            'start_date',
            'end_date',
            'counterparty_name',
            'jurisdiction',
            'notice_period',
            'status',
            'upload_date',
            'days_remaining',
        ]
        read_only_fields = ['id', 'upload_date', 'days_remaining']

    def get_days_remaining(self, obj):
        """Compute days remaining from the stored end_date string."""
        from .status_calculator import calculate_days_remaining, format_days_remaining

        days = calculate_days_remaining(obj.end_date)
        return format_days_remaining(days)


class ContractListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for list views (fewer fields, better performance)."""

    class Meta:
        model = Contract
        fields = [
            'id',
            'document_name',
            'document_type',
            'status',
            'upload_date',
        ]
