from __future__ import annotations

from config import get_settings


def send_whatsapp_alert(to_number: str, message: str) -> str:
    """
    Send a WhatsApp message via Twilio. Returns the message SID.

    ``to_number`` should be in Twilio format: ``whatsapp:+14165551234``
    If the ``whatsapp:`` prefix is missing it is added automatically.
    """
    cfg = get_settings()

    if not cfg.twilio_account_sid or not cfg.twilio_auth_token:
        raise RuntimeError(
            "Twilio credentials not configured. "
            "Set TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN in your .env file."
        )

    try:
        from twilio.rest import Client  # lazy import
    except ImportError:
        raise RuntimeError(
            "Twilio SDK not installed. Run: pip install twilio"
        )

    if not to_number.startswith("whatsapp:"):
        to_number = f"whatsapp:{to_number}"

    client = Client(cfg.twilio_account_sid, cfg.twilio_auth_token)
    msg = client.messages.create(
        body=message,
        from_=cfg.twilio_whatsapp_from,
        to=to_number,
    )
    return msg.sid
