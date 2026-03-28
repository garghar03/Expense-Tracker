from __future__ import annotations

import csv
import io
import re
from datetime import date, datetime
from typing import Any

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

_DATE_FORMATS = [
    "%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%m-%d-%Y",
    "%b %d, %Y", "%B %d, %Y", "%d-%b-%Y", "%d-%b-%y",
    "%m/%d/%y", "%Y/%m/%d",
]


def _parse_date(s: str) -> date | None:
    s = s.strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def _parse_amount(s: str) -> tuple[float, str]:
    """Return (positive_amount, 'debit'|'credit').
    Parentheses like (123.45) and leading minus sign mean debit.
    """
    cleaned = re.sub(r"[,$\s]", "", s.strip())
    neg = cleaned.startswith("-") or (cleaned.startswith("(") and cleaned.endswith(")"))
    cleaned = cleaned.lstrip("-").strip("()")
    try:
        val = float(cleaned)
    except ValueError:
        return 0.0, "debit"
    return round(abs(val), 2), "debit" if neg else "credit"


def _find_col(headers_lower: dict[str, str], candidates: list[str]) -> str | None:
    for c in candidates:
        if c in headers_lower:
            return headers_lower[c]
    return None


# ---------------------------------------------------------------------------
# CSV parser
# ---------------------------------------------------------------------------

def parse_csv_statement(file_bytes: bytes, file_name: str) -> list[dict[str, Any]]:
    """
    Auto-detect columns and parse a CSV credit-card / bank statement.
    Returns a list of normalised transaction dicts (amount always positive).
    """
    text = file_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))

    if not reader.fieldnames:
        return []

    hl = {h.lower().strip(): h for h in reader.fieldnames}

    date_col = _find_col(hl, ["transaction date", "trans date", "date", "transaction_date"])
    posted_col = _find_col(hl, ["posting date", "posted date", "post date", "value date"])
    vendor_col = _find_col(hl, [
        "description", "transaction description", "payee", "merchant",
        "vendor", "name", "details",
    ])
    amount_col = _find_col(hl, ["amount", "transaction amount", "net amount"])
    debit_col = _find_col(hl, ["debit", "debit amount", "withdrawals", "payment amount"])
    credit_col = _find_col(hl, ["credit", "credit amount", "deposits", "payments"])

    transactions: list[dict[str, Any]] = []
    for row in reader:
        raw_date = (row.get(date_col, "") if date_col else "").strip()
        if not raw_date:
            continue
        txn_date = _parse_date(raw_date)
        if not txn_date:
            continue

        vendor = (row.get(vendor_col, "") if vendor_col else "").strip() or "Unknown"

        # Determine amount + direction
        if debit_col and credit_col:
            debit_str = (row.get(debit_col) or "").strip()
            credit_str = (row.get(credit_col) or "").strip()
            if debit_str:
                amount, txn_type = _parse_amount(debit_str)
                txn_type = "debit"  # column name forces direction
            elif credit_str:
                amount, txn_type = _parse_amount(credit_str)
                txn_type = "credit"
            else:
                continue
        elif amount_col:
            amount, txn_type = _parse_amount(row.get(amount_col, "0"))
        else:
            continue

        if amount == 0:
            continue

        posted_date: date | None = None
        if posted_col and posted_col != date_col:
            posted_date = _parse_date(row.get(posted_col, "") or "")

        transactions.append({
            "transaction_date": txn_date,
            "posted_date": posted_date,
            "vendor": vendor[:255],
            "place": None,
            "amount": amount,
            "currency": "CAD",
            "transaction_type": txn_type,
            "source_file_name": file_name,
        })

    return transactions


# ---------------------------------------------------------------------------
# PDF text extractor
# ---------------------------------------------------------------------------

def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extract plain text from a PDF using PyMuPDF (fitz)."""
    try:
        import fitz  # PyMuPDF
    except ImportError:
        raise RuntimeError(
            "PyMuPDF is required for PDF parsing. Install it with: pip install pymupdf"
        )
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    pages = [page.get_text() for page in doc]
    doc.close()
    return "\n".join(pages)
