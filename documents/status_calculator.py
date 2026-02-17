"""
Universal Document Status Calculator.

Calculates status and days remaining for any document type
based on extracted start and end dates.
"""

import logging
import re
from datetime import datetime

from dateutil import parser as dateutil_parser

logger = logging.getLogger(__name__)

# =============================================================================
# DATE PARSING
# =============================================================================

_DATE_FORMATS = [
    '%d/%m/%Y', '%m/%d/%Y', '%Y/%m/%d',
    '%d-%m-%Y', '%m-%d-%Y', '%Y-%m-%d',
    '%d.%m.%Y',
    '%d %B %Y', '%B %d, %Y', '%B %d %Y',
    '%d %b %Y', '%b %d, %Y', '%b %d %Y',
    '%d/%B/%Y', '%d/%b/%Y',
]

_SLASH_MONTH_RE = re.compile(r'(\d+)/([A-Za-z]+)/(\d+)')


def parse_date(date_string: str | None) -> datetime | None:
    """
    Parse a wide range of date formats into a datetime object.

    Tries common formats first, then falls back to dateutil fuzzy parsing.

    Args:
        date_string: Raw date string to parse.

    Returns:
        Parsed datetime or None if parsing fails.
    """
    if not date_string:
        return None

    date_string = date_string.strip()

    # Try explicit formats first (faster than dateutil)
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(date_string, fmt)
        except ValueError:
            continue

    # Fallback: clean separators and try dateutil
    try:
        cleaned = _SLASH_MONTH_RE.sub(r'\1 \2 \3', date_string)
        return dateutil_parser.parse(cleaned, fuzzy=True, dayfirst=True)
    except (ValueError, OverflowError) as exc:
        logger.warning('Could not parse date "%s": %s', date_string, exc)
        return None


# =============================================================================
# STATUS CALCULATION
# =============================================================================


def _get_today() -> datetime:
    """Get today's date at midnight (testable helper)."""
    return datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)


def calculate_days_remaining(end_date_str: str | None) -> int | None:
    """
    Calculate days remaining until a document's end/expiry date.

    Returns:
        Positive int if not yet expired, negative if expired, None if no date.
    """
    end_date = parse_date(end_date_str)
    if not end_date:
        return None

    return (end_date - _get_today()).days


def calculate_status(
    start_date_str: str | None,
    end_date_str: str | None,
    expiring_threshold: int = 30,
) -> str:
    """
    Calculate the universal status of a document.

    Args:
        start_date_str: Start/issue date string.
        end_date_str: End/expiry date string.
        expiring_threshold: Days before expiry to flag as "Expiring Soon".

    Returns:
        One of: 'Active', 'Expiring Soon', 'Expired', 'Not Started', 'Unknown'.
    """
    start_date = parse_date(start_date_str)
    end_date = parse_date(end_date_str)
    today = _get_today()

    # Future start date
    if start_date and today < start_date:
        return 'Not Started'

    # No end date → indefinite validity (Birth Certs, Degrees, etc.)
    if not end_date:
        return 'Active' if start_date else 'Unknown'

    # Already expired
    if today > end_date:
        return 'Expired'

    # Expiring soon
    days_remaining = (end_date - today).days
    if days_remaining <= expiring_threshold:
        return 'Expiring Soon'

    return 'Active'


def get_contract_details(
    start_date_str: str | None,
    end_date_str: str | None,
    upload_date: datetime | None = None,
) -> dict:
    """
    Compute status, days remaining, and formatted upload date.

    Args:
        start_date_str: Start date string.
        end_date_str: End date string.
        upload_date: When the document was uploaded.

    Returns:
        Dict with 'status', 'days_remaining', and 'upload_date' keys.
    """
    status = calculate_status(start_date_str, end_date_str)
    days_remaining = calculate_days_remaining(end_date_str)

    if upload_date:
        upload_date_formatted = (
            upload_date if isinstance(upload_date, str)
            else upload_date.strftime('%Y-%m-%d %H:%M:%S')
        )
    else:
        upload_date_formatted = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    return {
        'status': status,
        'days_remaining': days_remaining,
        'upload_date': upload_date_formatted,
    }


def format_days_remaining(days: int | None) -> str:
    """
    Format days remaining into a human-readable string.

    Args:
        days: Number of days remaining (negative = expired).

    Returns:
        Formatted string like "30 days remaining" or "Expired 5 days ago".
    """
    if days is None:
        return 'No Expiry / Indefinite'
    if days < 0:
        return f'Expired {abs(days)} days ago'
    if days == 0:
        return 'Expires today'
    if days == 1:
        return '1 day remaining'
    return f'{days} days remaining'
