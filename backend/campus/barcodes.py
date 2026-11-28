import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.campus.models import PhysicalCopy


# A barcode is "<owning campus letter>-<digits>", e.g. "A-000123".
# The prefix lets any campus see who owns a copy from the barcode alone.
BARCODE_PATTERN = re.compile(r"^([ABC])-(\d{6,12})$")
BARCODE_DIGITS = 6


def normalize_barcode(barcode: str) -> str:
    """Trim and upper-case a barcode, e.g. ' a-000123 ' -> 'A-000123'."""
    return barcode.strip().upper()


def owning_campus_of(barcode: str) -> str | None:
    """Return the campus letter encoded in a barcode, or None if malformed."""
    match = BARCODE_PATTERN.fullmatch(normalize_barcode(barcode))

    return match.group(1) if match else None


def next_barcode(session: Session, campus_id: str) -> str:
    """Return the next sequential barcode for this campus.

    Barcodes are zero padded, so ordering by length and then text gives the
    numerically largest one. Concurrent creates can still pick the same
    value; the caller relies on the unique constraint and retries.
    """
    prefix = f"{campus_id}-"

    latest = session.scalar(
        select(PhysicalCopy.barcode)
        .where(PhysicalCopy.barcode.like(f"{prefix}%"))
        .order_by(
            func.length(PhysicalCopy.barcode).desc(),
            PhysicalCopy.barcode.desc(),
        )
        .limit(1)
    )

    number = 1

    if latest is not None:
        match = BARCODE_PATTERN.fullmatch(latest)

        if match is not None:
            number = int(match.group(2)) + 1

    return f"{prefix}{number:0{BARCODE_DIGITS}d}"
