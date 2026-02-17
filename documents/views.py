"""
API views for document upload and analysis.

Handles file upload, text extraction from multiple formats,
field extraction, status calculation, and database persistence.
"""

import io
import logging
from datetime import datetime

import pdfplumber
import pytesseract
from PIL import Image
from docx import Document
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response

from .models import Contract
from .serializers import ContractSerializer, ContractListSerializer
from .extractor import extract_fields
from .status_calculator import get_contract_details, format_days_remaining

logger = logging.getLogger(__name__)

# =============================================================================
# CONSTANTS
# =============================================================================

MAX_FILE_SIZE_MB = 10
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024

ALLOWED_EXTENSIONS = {
    '.pdf', '.docx', '.txt',
    '.png', '.jpg', '.jpeg', '.tiff', '.bmp',
}

# =============================================================================
# FILE PROCESSING HELPERS
# =============================================================================


def _get_file_extension(filename: str) -> str:
    """Extract lowercase file extension from filename."""
    dot_index = filename.rfind('.')
    if dot_index == -1:
        return ''
    return filename[dot_index:].lower()


def _validate_file(file_obj) -> tuple[bool, str]:
    """
    Validate uploaded file for size and extension.
    Returns (is_valid, error_message).
    """
    if not file_obj:
        return False, 'No file provided.'

    extension = _get_file_extension(file_obj.name)
    if extension not in ALLOWED_EXTENSIONS:
        allowed = ', '.join(sorted(ALLOWED_EXTENSIONS))
        return False, f'Unsupported file type "{extension}". Allowed: {allowed}'

    if file_obj.size > MAX_FILE_SIZE_BYTES:
        return False, f'File too large ({file_obj.size / 1024 / 1024:.1f} MB). Maximum: {MAX_FILE_SIZE_MB} MB.'

    return True, ''


def _extract_text_from_pdf(file_content: bytes) -> tuple[str, dict]:
    """Extract text from PDF file bytes."""
    text = ''
    metadata = {'file_type': 'PDF Document', 'method': 'pdfplumber'}

    with pdfplumber.open(io.BytesIO(file_content)) as pdf:
        metadata['pages'] = len(pdf.pages)
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text

    return text, metadata


def _extract_text_from_docx(file_content: bytes) -> tuple[str, dict]:
    """Extract text from DOCX file bytes."""
    metadata = {'file_type': 'Word Document', 'method': 'python-docx'}

    doc = Document(io.BytesIO(file_content))
    text = '\n'.join(para.text for para in doc.paragraphs)

    return text, metadata


def _extract_text_from_txt(file_content: bytes) -> tuple[str, dict]:
    """Extract text from plain text file bytes."""
    metadata = {'file_type': 'Text File'}

    try:
        text = file_content.decode('utf-8')
        metadata['method'] = 'text (utf-8)'
    except UnicodeDecodeError:
        text = file_content.decode('latin-1')
        metadata['method'] = 'text (latin-1 fallback)'

    return text, metadata


def _extract_text_from_image(file_content: bytes) -> tuple[str, dict]:
    """Extract text from image file using OCR."""
    metadata = {'file_type': 'Image', 'method': 'OCR (Tesseract)'}

    image = Image.open(io.BytesIO(file_content))
    text = pytesseract.image_to_string(image)

    return text, metadata


# File extension → extraction function mapping
_EXTRACTORS = {
    '.pdf': _extract_text_from_pdf,
    '.docx': _extract_text_from_docx,
    '.txt': _extract_text_from_txt,
    '.png': _extract_text_from_image,
    '.jpg': _extract_text_from_image,
    '.jpeg': _extract_text_from_image,
    '.tiff': _extract_text_from_image,
    '.bmp': _extract_text_from_image,
}


def _extract_text(filename: str, file_content: bytes) -> tuple[str, dict]:
    """
    Route file to appropriate text extractor based on extension.
    Returns (extracted_text, metadata_dict).
    Raises ValueError for unsupported types.
    """
    extension = _get_file_extension(filename)
    extractor = _EXTRACTORS.get(extension)

    if not extractor:
        raise ValueError(f'No extractor available for "{extension}"')

    return extractor(file_content)


# =============================================================================
# API VIEWSET
# =============================================================================


class ContractViewSet(viewsets.ModelViewSet):
    """
    API endpoint for contract/document management.

    Supports:
        - POST /api/contracts/upload/ — Upload & analyze a document
        - GET  /api/contracts/        — List all analyzed documents
        - GET  /api/contracts/{id}/   — Retrieve a single document
        - DELETE /api/contracts/{id}/ — Delete a document record
    """

    queryset = Contract.objects.all()
    parser_classes = (MultiPartParser, FormParser)

    def get_serializer_class(self):
        """Use lightweight serializer for list actions."""
        if self.action == 'list':
            return ContractListSerializer
        return ContractSerializer

    @action(detail=False, methods=['post'], url_path='upload')
    def upload_document(self, request):
        """
        Upload a document for analysis.

        Accepts: PDF, DOCX, TXT, PNG, JPG, JPEG, TIFF, BMP
        Max size: 10 MB

        Returns extracted fields including document type, dates,
        parties, jurisdiction, notice period, and computed status.
        """
        file_obj = request.FILES.get('file')

        # --- Validation ---
        is_valid, error_msg = _validate_file(file_obj)
        if not is_valid:
            return Response(
                {'error': error_msg},
                status=status.HTTP_400_BAD_REQUEST,
            )

        filename = file_obj.name
        file_content = file_obj.read()

        try:
            # --- Text extraction ---
            text, doc_metadata = _extract_text(filename, file_content)
            doc_metadata['text_length'] = len(text)
            doc_metadata['extension'] = _get_file_extension(filename)

            logger.info(
                'Text extracted from "%s" (%s, %d chars)',
                filename, doc_metadata['method'], len(text),
            )

            # --- Field extraction ---
            extracted = extract_fields(text, filename)

            # --- Status calculation ---
            contract_details = get_contract_details(
                extracted['start_date'],
                extracted['end_date'],
                upload_date=datetime.now(),
            )

            # Enrich extracted data with computed fields
            extracted.update({
                'file_format': doc_metadata.get('file_type'),
                'extraction_method': doc_metadata.get('method'),
                'status': contract_details['status'],
                'days_remaining': contract_details['days_remaining'],
                'days_remaining_formatted': format_days_remaining(
                    contract_details['days_remaining']
                ),
                'upload_date': contract_details['upload_date'],
            })

            # --- Persist to database ---
            contract = Contract.objects.create(
                document_name=extracted['document_name'],
                document_type=extracted['document_type'],
                start_date=extracted.get('start_date') or '',
                end_date=extracted.get('end_date') or '',
                counterparty_name=extracted.get('counterparty_name') or '',
                jurisdiction=extracted.get('jurisdiction') or '',
                notice_period=extracted.get('notice_period') or '',
                status=contract_details['status'],
            )

            logger.info(
                'Contract #%d created: "%s" (%s) — %s',
                contract.id, filename, extracted['document_type'],
                contract_details['status'],
            )

            # --- Build response ---
            warning = extracted.get('warning')
            message = f'WARNING: {warning}' if warning else 'Document processed successfully'

            return Response(
                {
                    'success': True,
                    'message': message,
                    'extracted_data': extracted,
                    'document_metadata': doc_metadata,
                    'contract_id': contract.id,
                },
                status=status.HTTP_201_CREATED,
            )

        except ValueError as exc:
            logger.warning('Validation error processing "%s": %s', filename, exc)
            return Response(
                {'error': str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception:
            logger.exception('Unexpected error processing "%s"', filename)
            return Response(
                {'error': 'An internal error occurred while processing the document.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
