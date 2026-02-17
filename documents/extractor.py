"""
Universal Document Field Extractor.

Extracts structured fields from raw document text, supporting:
- Contracts, agreements, leases, NDAs
- Education documents (marksheets, degrees, certificates)
- Identity documents (passport, driving license, Aadhaar, PAN)
- Insurance, financial, medical, and property documents
"""

import logging
import re
from datetime import datetime

logger = logging.getLogger(__name__)

# =============================================================================
# DOCUMENT CLASSIFICATION
# =============================================================================

# Classification rules: (keywords_list_or_single, document_type)
# Ordered by specificity — most specific matches first.
_CLASSIFICATION_RULES = [
    # Legal / Contracts (most specific first)
    (['service agreement'], 'Service Agreement'),
    (['employment agreement', 'employment contract'], 'Employment Agreement'),
    (['lease agreement', 'rental agreement'], 'Lease Agreement'),
    (['non-disclosure', 'nda'], 'Non-Disclosure Agreement'),
    (['power of attorney'], 'Power of Attorney'),
    (['agreement'], 'Agreement'),
    (['contract'], 'Contract'),

    # Education
    (['marksheet', 'mark sheet', 'marks statement', 'grade sheet', 'report card', 'transcript'], 'Marksheet'),
    (['degree', 'bachelor', 'master', 'diploma'], 'Degree Certificate'),
    (['bonafide', 'bona fide', 'enrollment', 'enrolment'], 'Bonafide Certificate'),
    (['migration certificate'], 'Migration Certificate'),

    # Identity / Government
    (['passport'], 'Passport'),
    (['driving licence', 'driving license', "driver's license", 'driver license'], 'Driving License'),
    (['aadhaar', 'aadhar', 'uid'], 'Aadhaar Card'),
    (['pan card', 'permanent account number'], 'PAN Card'),
    (['voter id', 'election card', 'electoral'], 'Voter ID'),
    (['birth certificate'], 'Birth Certificate'),

    # Insurance
    (['insurance policy', 'life insurance', 'health insurance', 'motor insurance', 'vehicle insurance'], 'Insurance Policy'),
    (['insurance'], 'Insurance Document'),

    # Professional
    (['experience certificate', 'relieving letter'], 'Experience Certificate'),
    (['offer letter', 'appointment letter'], 'Offer Letter'),
    (['salary slip', 'pay slip', 'payslip'], 'Salary Slip'),

    # Financial
    (['bank statement'], 'Bank Statement'),
    (['tax return', 'itr', 'income tax'], 'Tax Document'),

    # Licenses / Permits
    (['license', 'licence', 'permit'], 'License / Permit'),

    # Certificates
    (['certificate'], 'Certificate'),

    # Medical
    (['medical report', 'prescription', 'lab report', 'diagnostic'], 'Medical Report'),
    (['fitness certificate', 'medical certificate'], 'Medical Certificate'),

    # Property
    (['sale deed', 'property', 'registration'], 'Property Document'),
]

# Documents that don't expire
_LIFETIME_DOCUMENT_TYPES = frozenset({
    'Birth Certificate', 'Degree Certificate', 'Marksheet', 'PAN Card',
    'Aadhaar Card', 'Voter ID', 'Bonafide Certificate', 'Migration Certificate',
})

_VALID_MONTHS = frozenset({
    'january', 'february', 'march', 'april', 'may', 'june',
    'july', 'august', 'september', 'october', 'november', 'december',
    'jan', 'feb', 'mar', 'apr', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec',
})


def classify_document(text: str, filename: str = '') -> str:
    """
    Classify a document type based on keywords in text and filename.

    Args:
        text: Extracted document text.
        filename: Original filename (used as additional signal).

    Returns:
        Classified document type string.
    """
    combined = f'{text} {filename}'.lower()

    # Check special case: invoice in filename
    if re.search(r'\binvoice\b', filename.lower()):
        return 'Invoice'

    for keywords, doc_type in _CLASSIFICATION_RULES:
        if any(kw in combined for kw in keywords):
            return doc_type

    return 'General Document'


# =============================================================================
# DATE EXTRACTION
# =============================================================================

# Compiled regex patterns for date extraction (compiled once for performance)
_DATE_PATTERNS = [
    # DD/MM/YYYY or MM/DD/YYYY or DD-MM-YYYY
    (re.compile(r'\b(\d{1,2})[\/\-\.](\d{1,2})[\/\-\.](\d{4})\b'), 'numeric'),
    # YYYY-MM-DD or YYYY/MM/DD
    (re.compile(r'\b(\d{4})[\/\-](\d{1,2})[\/\-](\d{1,2})\b'), 'iso'),
    # DD/MM/YY or MM/DD/YY
    (re.compile(r'\b(\d{1,2})[\/\-](\d{1,2})[\/\-](\d{2})\b'), 'short_year'),
    # Month DD, YYYY (e.g., January 15, 2024)
    (re.compile(r'\b([A-Za-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b'), 'month_first'),
    # DD Month YYYY (e.g., 15 January 2024)
    (re.compile(r'\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)\s+(\d{4})\b'), 'day_first'),
    # DD/Month/YYYY (e.g., 01/January/2024)
    (re.compile(r'\b(\d{1,2})/([A-Za-z]+)/(\d{4})\b'), 'slash_month'),
]


def extract_dates(text: str) -> list[str]:
    """
    Extract all unique date strings from document text.

    Supports multiple formats: DD/MM/YYYY, YYYY-MM-DD,
    "Month DD, YYYY", "DD Month YYYY", etc.

    Returns:
        List of unique date strings in order of appearance.
    """
    seen = set()
    unique_dates = []

    for pattern, kind in _DATE_PATTERNS:
        for match in pattern.finditer(text):
            groups = match.groups()

            # Validate month names for text-based patterns
            if kind in ('month_first', 'day_first', 'slash_month'):
                month_idx = 0 if kind == 'month_first' else 1
                if groups[month_idx].lower() not in _VALID_MONTHS:
                    continue

            raw_match = match.group(0)
            if raw_match not in seen:
                seen.add(raw_match)
                unique_dates.append(raw_match)

    return unique_dates


# =============================================================================
# DATE LABELLING (start/end assignment)
# =============================================================================

# Keywords that hint at START/ISSUE date
_START_KEYWORDS = [
    re.compile(
        r'(?:effective|start|commencement|begins?|commence[sd]?|from|'
        r'issue[sd]?|dated|date of issue|enrollment|admission|onward|'
        r'joined|joining)\s*(?:date)?[:\s]*',
        re.IGNORECASE,
    ),
]

# Keywords that hint at END/EXPIRY date
_END_KEYWORDS = [
    re.compile(
        r'(?:end|expir(?:y|es|ation)|terminat(?:e|ion|es)|until|'
        r'valid until|valid upto|valid up to|valid till|valid through|'
        r'due|maturity|renewal|lapse|last date|validity|to date|'
        r'finish|completion|closing)\s*(?:date)?[:\s]*',
        re.IGNORECASE,
    ),
    re.compile(r'(?:use by|best before|discard after)[:\s]*', re.IGNORECASE),
    re.compile(r'(?:return|arrival|journey|travel)\s*(?:date)?[:\s]*', re.IGNORECASE),
]


def pick_start_and_end(
    dates: list[str],
    text: str,
    doc_type: str,
) -> tuple[str | None, str | None]:
    """
    Intelligently assign start_date and end_date from extracted dates
    using contextual clues from surrounding text.

    Args:
        dates: List of extracted date strings.
        text: Full document text (for context analysis).
        doc_type: Classified document type.

    Returns:
        Tuple of (start_date, end_date), either may be None.
    """
    if not dates:
        return None, None

    contextual_start = None
    contextual_end = None

    for date_str in dates:
        escaped = re.escape(date_str)
        for m in re.finditer(escaped, text, re.IGNORECASE):
            # Get 120 chars before the date for context
            start_pos = max(0, m.start() - 120)
            context_before = text[start_pos:m.start()]

            # Check end keywords first (more specific)
            is_end = any(kw.search(context_before) for kw in _END_KEYWORDS)
            if is_end and contextual_end is None:
                contextual_end = date_str
                continue

            # Check start keywords
            is_start = any(kw.search(context_before) for kw in _START_KEYWORDS)
            if is_start and contextual_start is None:
                contextual_start = date_str

    # Lifetime documents: don't assign an end date unless explicitly found
    if doc_type in _LIFETIME_DOCUMENT_TYPES and not contextual_end:
        return (contextual_start or dates[0] if dates else None), None

    # Use context-based dates if found
    if contextual_start or contextual_end:
        fallback_end = dates[1] if len(dates) > 1 else None
        return (
            contextual_start or dates[0],
            contextual_end or fallback_end,
        )

    # Fallback: first = start, second = end
    if len(dates) >= 2:
        return dates[0], dates[1]
    if len(dates) == 1:
        return dates[0], None

    return None, None


# =============================================================================
# COUNTERPARTY / ISSUER EXTRACTION
# =============================================================================


def _clean_org_name(raw: str | None) -> str | None:
    """Sanitize an organization/counterparty name."""
    if not raw:
        return None

    name = raw.strip()
    # Remove possessive forms
    name = re.sub(r"'s\s+.*$", '', name)
    # Remove legal preamble
    name = re.sub(
        r'^(?:by\s+and\s+between|and\s+between|between|and|or|with|for|by)\s+',
        '', name, flags=re.IGNORECASE,
    )
    name = re.sub(r'^(?:and|by|or|for)\s+', '', name, flags=re.IGNORECASE)
    # Normalize whitespace
    name = re.sub(r'\s+', ' ', name).strip()
    # Remove trailing punctuation
    name = name.rstrip('.,;:')

    # Validate
    invalid_prefixes = (
        'the party', 'the client', 'director', 'witness', 'and ', 'by ', 'or ',
    )
    invalid_names = {'private', 'limited', 'company', 'and', 'by', 'between'}

    if (3 < len(name) < 120
            and not name.lower().startswith(invalid_prefixes)
            and name.lower() not in invalid_names
            and len(name.split()) <= 15):
        return name

    return None


# Pattern groups for counterparty extraction by document type
_EDUCATION_ORG_PATTERNS = [
    re.compile(
        r'(?:board|university|institute|institution|school|college|academy)'
        r'[:\s]+([A-Z][A-Za-z\s&,\.]+?)(?:\n|,|\(|\.)',
        re.IGNORECASE | re.MULTILINE,
    ),
    re.compile(r'((?:Central|State)\s+Board\s+of\s+[A-Za-z\s]+)', re.IGNORECASE),
    re.compile(
        r'([A-Z][A-Za-z\s&]+(?:Board|University|Institute|Institution|School|College|Academy))',
        re.IGNORECASE,
    ),
    re.compile(
        r'(?:affiliated to|under)\s+([A-Z][A-Za-z\s&]+?)(?:\n|,|\.)',
        re.IGNORECASE | re.MULTILINE,
    ),
]

_INSURANCE_ORG_PATTERNS = [
    re.compile(
        r'(?:insurer|insured by|underwritten by|company)'
        r'[:\s]+([A-Z][A-Za-z\s&,\.]+?)(?:\n|,|\(|\.)',
        re.IGNORECASE | re.MULTILINE,
    ),
    re.compile(
        r'([A-Z][A-Za-z\s&]+(?:Insurance|Assurance)\s+(?:Co|Company|Corporation|Ltd)\.?)',
        re.IGNORECASE,
    ),
]

_GOVERNMENT_ORG_PATTERNS = [
    re.compile(
        r'(?:issued by|issuing authority|authority|government of|office of)'
        r'[:\s]+([A-Z][A-Za-z\s&,\.]+?)(?:\n|,|\(|\.)',
        re.IGNORECASE | re.MULTILINE,
    ),
    re.compile(
        r'((?:Government|Govt|Ministry|Department|Dept)\s+of\s+[A-Za-z\s]+)',
        re.IGNORECASE,
    ),
]

_COMPANY_SUFFIX_PATTERN = re.compile(
    r'\b([A-Z][A-Za-z\s&,\.]+?'
    r'(?:LLC|LLP|Ltd|Inc|Corp|Corporation|Company|Limited|Pvt|Private)\.?)\b',
    re.IGNORECASE,
)

_FALLBACK_ORG_PATTERNS = [
    re.compile(r'between\s+(.+?)\s+and\s+(.+?)(?:\s+|,|\(|")', re.IGNORECASE | re.MULTILINE),
    re.compile(r'party[:\s]+([A-Z][A-Za-z\s&,\.]+?)(?:\n|,|\()', re.IGNORECASE | re.MULTILINE),
    re.compile(
        r'(?:client|customer|vendor|supplier|employer)[:\s]+([A-Z][A-Za-z\s&,\.]+?)(?:\n|,|\()',
        re.IGNORECASE | re.MULTILINE,
    ),
    re.compile(
        r'(?:issued by|from|organisation|organization)[:\s]+([A-Z][A-Za-z\s&,\.]+?)(?:\n|,|\(|\.)',
        re.IGNORECASE | re.MULTILINE,
    ),
]

_EDUCATION_DOC_TYPES = frozenset({
    'Marksheet', 'Degree Certificate', 'Bonafide Certificate', 'Migration Certificate',
})

_GOVERNMENT_DOC_TYPES = frozenset({
    'Passport', 'Driving License', 'Aadhaar Card', 'PAN Card',
    'Voter ID', 'Birth Certificate', 'License / Permit',
})


def extract_counterparty(text: str, doc_type: str) -> str | None:
    """
    Extract the issuing authority or counterparty from document text.

    Uses document-type-specific patterns first, then falls back
    to generic company name detection.
    """
    # Select type-specific patterns
    type_patterns = []
    if doc_type in _EDUCATION_DOC_TYPES:
        type_patterns = _EDUCATION_ORG_PATTERNS
    elif 'Insurance' in doc_type:
        type_patterns = _INSURANCE_ORG_PATTERNS
    elif doc_type in _GOVERNMENT_DOC_TYPES:
        type_patterns = _GOVERNMENT_ORG_PATTERNS

    # Try type-specific patterns
    for pattern in type_patterns:
        m = pattern.search(text)
        if m:
            name = _clean_org_name(m.group(1))
            if name:
                return name

    # Generic: company names with legal suffixes
    matches = _COMPANY_SUFFIX_PATTERN.findall(text)
    if matches:
        suffix_check = re.compile(
            r'(?:LLC|LLP|Ltd|Inc|Corp|Corporation|Company|Limited|Pvt|Private)\.?$',
            re.IGNORECASE,
        )
        for match in matches:
            name = _clean_org_name(match)
            if name and suffix_check.search(name):
                if not re.match(r'^(?:and|by|or|for|between)\s', name, re.IGNORECASE):
                    return name

    # Fallback contextual patterns
    for pattern in _FALLBACK_ORG_PATTERNS:
        m = pattern.search(text)
        if m:
            if len(m.groups()) == 2:
                for party in m.groups():
                    party = party.strip()
                    if re.search(r'(?:LLC|LLP|Ltd|Inc|Corp|Corporation|Company)', party, re.IGNORECASE):
                        name = _clean_org_name(party)
                        if name:
                            return name
            else:
                name = _clean_org_name(m.group(1))
                if name:
                    return name

    return None


# =============================================================================
# JURISDICTION EXTRACTION
# =============================================================================

_JURISDICTION_PATTERNS = [
    re.compile(r'(?:governing law|jurisdiction|governed by)[:\s]+([A-Za-z\s]+?)(?:\.|,|\n)', re.IGNORECASE),
    re.compile(r'laws of\s+([A-Za-z\s]+?)(?:\.|,|\n)', re.IGNORECASE),
    re.compile(r'courts of\s+([A-Za-z\s]+?)(?:\.|,|\n)', re.IGNORECASE),
    re.compile(r'(?:state|place|district|city)\s+of\s+([A-Za-z\s]+?)(?:\.|,|\n)', re.IGNORECASE),
    re.compile(r'(?:issued at|place of issue|registered at)[:\s]+([A-Za-z\s]+?)(?:\.|,|\n)', re.IGNORECASE),
    re.compile(r'(?:affiliated to.*?in|located (?:at|in))\s+([A-Za-z\s]+?)(?:\.|,|\n)', re.IGNORECASE),
]


def extract_jurisdiction(text: str, doc_type: str) -> str | None:
    """Extract jurisdiction or location from document text."""
    for pattern in _JURISDICTION_PATTERNS:
        m = pattern.search(text)
        if m:
            jurisdiction = re.sub(r'\s+', ' ', m.group(1).strip())
            if 2 < len(jurisdiction) < 50:
                return jurisdiction

    return None


# =============================================================================
# NOTICE PERIOD EXTRACTION
# =============================================================================

_WORD_TO_NUMBER = {
    'one': '1', 'two': '2', 'three': '3', 'four': '4', 'five': '5',
    'six': '6', 'seven': '7', 'eight': '8', 'nine': '9', 'ten': '10',
    'eleven': '11', 'twelve': '12', 'fifteen': '15', 'twenty': '20',
    'thirty': '30', 'forty-five': '45', 'forty five': '45',
    'sixty': '60', 'ninety': '90',
}

# Pre-compiled legal cleanup patterns
_LEGAL_CLEANUP = [
    re.compile(r'([a-z]+)\s*\(\s*(\d+)\s*\)'),   # thirty (30) → 30
    re.compile(r'(\d+)\s*\(\s*([a-z]+)\s*\)'),     # 30 (thirty) → 30
    re.compile(r'\(\s*(\d+)\s*\)'),                 # (30) → 30
]

_NUMERIC_NOTICE_PATTERNS = [
    # Contract / General
    re.compile(r'terminat\w*\s+(?:this\s+agreement\s+)?(?:with|by giving|by providing)\s+(\d+)\s*[-–]?\s*(days?|months?|weeks?)\s*(?:[\'\'s]*\s+)?(?:prior\s+)?(?:written\s+)?(?:advance\s+)?notice'),
    re.compile(r'(\d+)\s*[-–]?\s*(days?|months?|weeks?)[\'\'s]*\s+(?:prior\s+)?(?:written\s+)?(?:advance\s+)?notice'),
    re.compile(r'notice\s+(?:period\s+)?of\s+(\d+)\s*[-–]?\s*(days?|months?|weeks?)'),
    re.compile(r'(\d+)\s*[-–]?\s*(days?|months?|weeks?)\s+prior\s+(?:written\s+)?notice'),
    # Employment
    re.compile(r'resignation\s+notice\s+(?:period\s+)?(?:of\s+)?(\d+)\s*[-–]?\s*(days?|months?|weeks?)'),
    re.compile(r'serve\s+(?:a\s+)?notice\s+(?:period\s+)?of\s+(\d+)\s*[-–]?\s*(days?|months?|weeks?)'),
    re.compile(r'probation\w*\s+notice\s+(?:period\s+)?(?:of\s+)?(\d+)\s*[-–]?\s*(days?|months?|weeks?)'),
    # Insurance
    re.compile(r'cancellation\s+notice\s+(?:period\s+)?(?:of\s+)?(\d+)\s*[-–]?\s*(days?|months?|weeks?)'),
    re.compile(r'(?:claim|intimate|inform|report).*?(?:with)?in\s+(\d+)\s*[-–]?\s*(days?|months?|weeks?)'),
    # Lease / Rental
    re.compile(r'vacat\w*\s+(?:with\s+)?(?:a\s+)?notice\s+(?:period\s+)?(?:of\s+)?(\d+)\s*[-–]?\s*(days?|months?|weeks?)'),
    re.compile(r'eviction\s+notice\s+(?:period\s+)?(?:of\s+)?(\d+)\s*[-–]?\s*(days?|months?|weeks?)'),
    # License / Renewal
    re.compile(r'renewal\s+notice\s+(?:of\s+)?(\d+)\s*[-–]?\s*(days?|months?|weeks?)'),
    re.compile(r'renew\w*\s+(?:at\s+least\s+)?(\d+)\s*[-–]?\s*(days?|months?|weeks?)\s+(?:before|prior|in advance)'),
    # Generic
    re.compile(r'(?:with)?in\s+(\d+)\s*[-–]?\s*(days?|months?|weeks?)\s+of\s+(?:such\s+)?notice'),
    re.compile(r'(\d+)\s+calendar\s+(days?)\s+(?:prior\s+)?(?:written\s+)?notice'),
]

_NOTICE_CONTEXT_KEYWORDS = [
    'notice period', 'notice of termination', 'termination notice',
    'resignation notice', 'cancellation notice', 'eviction notice',
    'vacate notice', 'renewal notice', 'prior notice', 'advance notice',
    'prior intimation', 'advance intimation',
]


def _normalize_unit(unit_raw: str, number: int) -> str:
    """Normalize time unit: 'day' → 'days', 'month' → 'months', etc."""
    base = unit_raw.lower().rstrip('s')
    return base if number == 1 else f'{base}s'


def extract_notice_period(text: str) -> str | None:
    """
    Extract notice/cancellation/warning period from document text.

    Supports contracts, employment, insurance, lease, license,
    and general document types.

    Returns:
        Human-readable notice period (e.g., "30 days") or None.
    """
    text_lower = text.lower()

    # Clean legal-style redundancies: "thirty (30)" → "30"
    text_cleaned = text_lower
    text_cleaned = re.sub(r'([a-z]+)\s*\(\s*(\d+)\s*\)', r'\2', text_cleaned)
    text_cleaned = re.sub(r'(\d+)\s*\(\s*([a-z]+)\s*\)', r'\1', text_cleaned)
    text_cleaned = re.sub(r'\(\s*(\d+)\s*\)', r'\1', text_cleaned)

    # Phase 1: Numeric patterns
    for pattern in _NUMERIC_NOTICE_PATTERNS:
        m = pattern.search(text_cleaned)
        if m:
            number = m.group(1)
            unit = _normalize_unit(m.group(2), int(number))
            return f'{number} {unit}'

    # Phase 2: Word-based numbers ("one month notice")
    word_alts = '|'.join(_WORD_TO_NUMBER.keys())
    word_patterns = [
        rf'({word_alts})\s*[-–]?\s*(days?|months?|weeks?)[\'\'s]*\s+(?:prior\s+)?(?:written\s+)?(?:advance\s+)?notice',
        rf'notice\s+(?:period\s+)?of\s+({word_alts})\s*[-–]?\s*(days?|months?|weeks?)',
        rf'terminat\w*\s+(?:this\s+agreement\s+)?(?:with|by giving)\s+({word_alts})\s*[-–]?\s*(days?|months?|weeks?)\s*(?:[\'\'s]*\s+)?notice',
        rf'resignation\s+notice\s+(?:of\s+)?({word_alts})\s*[-–]?\s*(days?|months?|weeks?)',
        rf'cancellation\s+notice\s+(?:of\s+)?({word_alts})\s*[-–]?\s*(days?|months?|weeks?)',
        rf'vacat\w*\s+(?:with\s+)?notice\s+(?:of\s+)?({word_alts})\s*[-–]?\s*(days?|months?|weeks?)',
    ]
    for pat_str in word_patterns:
        m = re.search(pat_str, text_cleaned)
        if m:
            num_word = m.group(1)
            unit_raw = m.group(2)
            number = _WORD_TO_NUMBER.get(num_word, num_word)
            unit = _normalize_unit(unit_raw, int(number))
            return f'{number} {unit}'

    # Phase 3: Context-based fallback
    for kw in _NOTICE_CONTEXT_KEYWORDS:
        idx = text_cleaned.find(kw)
        if idx != -1:
            start = max(0, idx - 40)
            end = min(len(text_cleaned), idx + len(kw) + 80)
            window = text_cleaned[start:end]
            m = re.search(r'(\d+)\s*[-–]?\s*(days?|months?|weeks?|years?)', window)
            if m:
                number = m.group(1)
                unit = _normalize_unit(m.group(2), int(number))
                return f'{number} {unit}'
            return 'Mentioned (duration not specified)'

    return None


# =============================================================================
# MASTER EXTRACTION FUNCTION
# =============================================================================


def extract_fields(text: str, filename: str) -> dict:
    """
    Universal field extractor for any document type.

    Performs document classification, date extraction, counterparty
    identification, jurisdiction detection, and notice period extraction.

    Args:
        text: Raw extracted text from the document.
        filename: Original filename.

    Returns:
        Dictionary with all extracted fields.
    """
    # Normalize whitespace for regex matching
    normalized_text = re.sub(r'\s+', ' ', text).strip()

    warning = None
    if len(normalized_text) < 50:
        warning = 'Likely scanned document (no text found). Results may be empty.'

    # 1. Classify
    doc_type = classify_document(normalized_text, filename)

    # 2. Extract dates
    dates = extract_dates(normalized_text)

    # 3. Assign start/end dates
    start_date, end_date = pick_start_and_end(dates, normalized_text, doc_type)

    # 4. Extract counterparty/issuer
    counterparty = extract_counterparty(normalized_text, doc_type)

    # 5. Extract jurisdiction
    jurisdiction = extract_jurisdiction(normalized_text, doc_type)

    # 6. Extract notice period
    notice_period = extract_notice_period(normalized_text)

    result = {
        'document_name': filename,
        'document_type': doc_type,
        'warning': warning,
        'start_date': start_date,
        'end_date': end_date,
        'counterparty_name': counterparty,
        'jurisdiction': jurisdiction,
        'notice_period': notice_period,
    }

    logger.info(
        'Extraction complete: type=%s, dates_found=%d, start=%s, end=%s, '
        'counterparty=%s, jurisdiction=%s, notice=%s, text_length=%d',
        doc_type, len(dates), start_date, end_date,
        counterparty, jurisdiction, notice_period, len(normalized_text),
    )

    return result