from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any

from services.extraction_llm import extract_from_bill_image

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tiff", ".tif"}


def process_bill_image(image_path: str, file_name: str) -> dict[str, Any] | None:
    """
    Extract a single transaction from a receipt/bill image.
    Returns a normalised transaction dict or None if extraction fails.
    """
    ext = Path(image_path).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported image format '{ext}'. "
            f"Accepted: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    extracted = extract_from_bill_image(image_path)
    if not extracted:
        return None

    amount = float(extracted.get("amount") or 0)
    if amount <= 0:
        return None

    # Normalise date — fall back to today if not parseable
    txn_date: date = date.today()
    raw_date = (extracted.get("transaction_date") or "").strip()
    if raw_date:
        try:
            txn_date = datetime.strptime(raw_date, "%Y-%m-%d").date()
        except ValueError:
            pass

    place = (extracted.get("place") or "").strip() or None
    if place and len(place) > 255:
        place = place[:255]

    return {
        "transaction_date": txn_date,
        "posted_date": None,
        "vendor": str(extracted.get("vendor", "Unknown"))[:255],
        "place": place,
        "amount": round(amount, 2),
        "currency": str(extracted.get("currency", "CAD"))[:3],
        "transaction_type": "debit",   # bills are always debits
        "confidence": float(extracted.get("confidence", 0.8)),
        "source_file_name": file_name,
        "raw_text": str(extracted),
    }
