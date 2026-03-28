from __future__ import annotations

import base64
import json
import mimetypes
from pathlib import Path
from typing import Any

from openai import OpenAI

from config import get_settings

# ---------------------------------------------------------------------------
# Shared JSON schemas
# ---------------------------------------------------------------------------

_TRANSACTIONS_SCHEMA = {
    "type": "object",
    "properties": {
        "transactions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "transaction_date": {"type": "string", "description": "ISO date YYYY-MM-DD"},
                    "posted_date": {"type": "string", "description": "ISO date YYYY-MM-DD or empty string"},
                    "vendor": {"type": "string"},
                    "place": {"type": "string", "description": "City or location, empty string if unknown"},
                    "amount": {"type": "number", "description": "Always positive"},
                    "transaction_type": {"type": "string", "enum": ["debit", "credit"]},
                    "currency": {"type": "string", "description": "ISO 4217 code, default CAD"},
                },
                "required": ["transaction_date", "vendor", "amount", "transaction_type"],
            },
        }
    },
    "required": ["transactions"],
}

_BILL_SCHEMA = {
    "type": "object",
    "properties": {
        "transaction_date": {"type": "string", "description": "YYYY-MM-DD, empty if not found"},
        "vendor": {"type": "string"},
        "place": {"type": "string", "description": "Store address or city, empty if not found"},
        "amount": {"type": "number", "description": "Total amount paid, always positive"},
        "currency": {"type": "string", "description": "ISO 4217 code, default CAD"},
        "confidence": {"type": "number", "description": "0.0 to 1.0 extraction confidence"},
    },
    "required": ["vendor", "amount"],
}


def _client() -> OpenAI:
    cfg = get_settings()
    if not cfg.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is not set – cannot use LLM extraction")
    return OpenAI(api_key=cfg.openai_api_key)


# ---------------------------------------------------------------------------
# Statement text → transactions
# ---------------------------------------------------------------------------

def extract_transactions_from_text(text: str) -> list[dict[str, Any]]:
    """Use LLM to parse statement text (e.g. extracted from a PDF) into transactions."""
    cfg = get_settings()
    client = _client()

    resp = client.chat.completions.create(
        model=cfg.openai_model,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a financial data extraction assistant for Canadian bank statements. "
                    "Extract every debit and credit transaction from the text. "
                    "Amounts must always be positive numbers. "
                    "Use transaction_type 'debit' for purchases/charges and 'credit' for payments/refunds. "
                    "Default currency is CAD. Return dates as YYYY-MM-DD."
                ),
            },
            {
                "role": "user",
                "content": f"Extract all transactions from this statement:\n\n{text[:14000]}",
            },
        ],
        response_format={"type": "json_object"},
        temperature=0,
    )

    try:
        data = json.loads(resp.choices[0].message.content or "{}")
        return data.get("transactions", [])
    except (json.JSONDecodeError, AttributeError):
        return []


# ---------------------------------------------------------------------------
# Bill image → single transaction
# ---------------------------------------------------------------------------

def extract_from_bill_image(image_path: str) -> dict[str, Any]:
    """Use GPT-4o vision to extract receipt details from an image file."""
    cfg = get_settings()
    client = _client()

    path = Path(image_path)
    mime_type = mimetypes.guess_type(str(path))[0] or "image/jpeg"
    with open(path, "rb") as fh:
        image_b64 = base64.b64encode(fh.read()).decode()

    resp = client.chat.completions.create(
        model=cfg.openai_model,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a receipt scanning assistant for Canadian expenses. "
                    "Extract the key fields from the bill image. "
                    "Return amounts as positive numbers, currency default CAD, "
                    "dates as YYYY-MM-DD, confidence between 0.0 and 1.0. "
                    "Respond with valid JSON only matching the schema: "
                    f"{json.dumps(_BILL_SCHEMA)}"
                ),
            },
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Extract bill details from this receipt:"},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{mime_type};base64,{image_b64}",
                            "detail": "high",
                        },
                    },
                ],
            },
        ],
        response_format={"type": "json_object"},
        temperature=0,
    )

    try:
        return json.loads(resp.choices[0].message.content or "{}")
    except (json.JSONDecodeError, AttributeError):
        return {}
