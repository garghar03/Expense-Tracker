from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from auth import get_current_user
from database import get_db
from models import AlertLog, User
from schemas import AlertLogResponse
from services.budget_service import check_and_alert
from services.whatsapp_service import send_whatsapp_alert

router = APIRouter(prefix="/api/v1/alerts", tags=["alerts"])


@router.get("", response_model=list[AlertLogResponse])
def list_alerts(
    month: str | None = None,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(AlertLog).filter(AlertLog.user_id == current_user.id)
    if month:
        q = q.filter(AlertLog.month == month)
    return q.order_by(AlertLog.created_at.desc()).offset(skip).limit(limit).all()


@router.post("/check/{month}", status_code=200)
def trigger_budget_check(
    month: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Manually trigger a budget check for the given month."""
    try:
        check_and_alert(db, current_user, month)
    except Exception as exc:
        raise HTTPException(500, f"Alert check failed: {exc}") from exc
    return {"detail": f"Budget check for {month} completed"}


@router.post("/test-whatsapp", status_code=200)
def test_whatsapp(
    current_user: User = Depends(get_current_user),
):
    """Send a test WhatsApp message to the user's configured number."""
    if not current_user.whatsapp_number:
        raise HTTPException(400, "No WhatsApp number set on your profile. Update via PATCH /api/v1/auth/me")

    try:
        sid = send_whatsapp_alert(
            to_number=current_user.whatsapp_number,
            message=(
                f"✅ *Expense Tracker – Test Message*\n\n"
                f"Hi {current_user.display_name}! Your WhatsApp notifications are working correctly.\n"
                f"Sent at {datetime.now().strftime('%Y-%m-%d %H:%M')} ET"
            ),
        )
    except Exception as exc:
        raise HTTPException(502, f"WhatsApp send failed: {exc}") from exc

    return {"detail": "Test message sent", "sid": sid}
