from __future__ import annotations

import calendar
import logging
from datetime import date, datetime

from sqlalchemy.orm import Session
from sqlalchemy import func

from models import AlertLog, Budget, Transaction, User

logger = logging.getLogger(__name__)


def _month_range(month: str) -> tuple[date, date]:
    """Return (first_day, last_day) for a YYYY-MM string."""
    year, mon = int(month[:4]), int(month[5:7])
    last_day = calendar.monthrange(year, mon)[1]
    return date(year, mon, 1), date(year, mon, last_day)


def get_month_spend(db: Session, user_id: int, month: str) -> tuple[float, float, float]:
    """
    Returns (total_debits, total_credits, net_spend) for the given month.
    net_spend = debits - credits.  Credits (refunds/payments) reduce effective spend.
    """
    start, end = _month_range(month)

    debits: float = db.query(func.coalesce(func.sum(Transaction.amount), 0)).filter(
        Transaction.user_id == user_id,
        Transaction.transaction_type == "debit",
        Transaction.transaction_date.between(start, end),
    ).scalar() or 0.0

    credits: float = db.query(func.coalesce(func.sum(Transaction.amount), 0)).filter(
        Transaction.user_id == user_id,
        Transaction.transaction_type == "credit",
        Transaction.transaction_date.between(start, end),
    ).scalar() or 0.0

    return round(debits, 2), round(credits, 2), round(debits - credits, 2)


def check_and_alert(db: Session, user: User, month: str) -> None:
    """
    Check whether net spend exceeds the budget threshold.
    If so, send a WhatsApp alert (de-duplicated per day with 10% spend-growth gate).
    """
    from services.whatsapp_service import send_whatsapp_alert  # lazy import

    budget = (
        db.query(Budget)
        .filter(Budget.user_id == user.id, Budget.month == month)
        .first()
    )
    if not budget or not budget.whatsapp_enabled:
        return

    _, _, net_spend = get_month_spend(db, user.id, month)
    threshold = budget.total_budget * (budget.alert_threshold_percent / 100.0)

    if net_spend < threshold:
        return

    over_by = round(net_spend - budget.total_budget, 2)

    # De-duplicate: skip if already alerted today and spend hasn't grown >10%
    today = datetime.now().date()
    today_start = datetime.combine(today, datetime.min.time())
    today_end = datetime.combine(today, datetime.max.time())
    last_alert = (
        db.query(AlertLog)
        .filter(
            AlertLog.user_id == user.id,
            AlertLog.month == month,
            AlertLog.created_at.between(today_start, today_end),
            AlertLog.whatsapp_status == "sent",
        )
        .order_by(AlertLog.created_at.desc())
        .first()
    )
    if last_alert and net_spend < last_alert.spent_amount * 1.10:
        return

    # Build top-3 vendor list for the message
    start, end = _month_range(month)
    top_vendors = (
        db.query(Transaction.vendor, func.sum(Transaction.amount).label("total"))
        .filter(
            Transaction.user_id == user.id,
            Transaction.transaction_type == "debit",
            Transaction.transaction_date.between(start, end),
        )
        .group_by(Transaction.vendor)
        .order_by(func.sum(Transaction.amount).desc())
        .limit(3)
        .all()
    )
    vendor_lines = "\n".join(f"  • {v.vendor}: ${v.total:,.2f}" for v in top_vendors)

    message = (
        f"🚨 *Budget Alert – {month}*\n\n"
        f"You have exceeded your monthly budget!\n\n"
        f"💰 Budget:  ${budget.total_budget:,.2f} CAD\n"
        f"💸 Spent:   ${net_spend:,.2f} CAD\n"
        f"📈 Over by: ${over_by:,.2f} CAD\n\n"
        f"🏆 Top spending vendors:\n{vendor_lines}"
    )

    to_number = user.whatsapp_number
    if not to_number:
        _log_alert(db, user.id, month, net_spend, budget.total_budget, over_by, "skipped")
        return

    try:
        sid = send_whatsapp_alert(to_number=to_number, message=message)
        _log_alert(db, user.id, month, net_spend, budget.total_budget, over_by, "sent", sid)
    except Exception as exc:
        logger.error("WhatsApp send failed for user %d: %s", user.id, exc)
        _log_alert(db, user.id, month, net_spend, budget.total_budget, over_by, "failed")
        raise


def _log_alert(
    db: Session,
    user_id: int,
    month: str,
    spent: float,
    budget_amount: float,
    over_by: float,
    status: str,
    sid: str | None = None,
) -> None:
    log = AlertLog(
        user_id=user_id,
        month=month,
        spent_amount=spent,
        budget_amount=budget_amount,
        over_by=over_by,
        whatsapp_status=status,
        whatsapp_message_sid=sid,
    )
    db.add(log)
    db.commit()
