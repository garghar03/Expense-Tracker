from __future__ import annotations

import logging
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

logger = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None


def start_scheduler(daily_hour: int = 9, daily_minute: int = 0) -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        return

    _scheduler = BackgroundScheduler(timezone="America/Toronto")
    _scheduler.add_job(
        _daily_budget_check,
        CronTrigger(hour=daily_hour, minute=daily_minute, timezone="America/Toronto"),
        id="daily_budget_check",
        replace_existing=True,
    )
    _scheduler.start()
    logger.info("Budget scheduler started – daily check at %02d:%02d ET", daily_hour, daily_minute)


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Budget scheduler stopped")


def _daily_budget_check() -> None:
    """Runs daily: check every active user's budget for the current month."""
    # Imports inside function to avoid circular imports at module load time.
    from database import SessionLocal  # noqa: PLC0415
    from models import Budget, User  # noqa: PLC0415
    from services.budget_service import check_and_alert  # noqa: PLC0415

    month = datetime.now().strftime("%Y-%m")
    db = SessionLocal()
    try:
        budgets = (
            db.query(Budget)
            .filter(Budget.month == month, Budget.whatsapp_enabled == True)  # noqa: E712
            .all()
        )
        for budget in budgets:
            user = (
                db.query(User)
                .filter(User.id == budget.user_id, User.is_active == True)  # noqa: E712
                .first()
            )
            if not user:
                continue
            try:
                check_and_alert(db, user, month)
            except Exception as exc:
                logger.error(
                    "Budget check failed for user %d (%s): %s",
                    user.id, user.email, exc,
                )
    finally:
        db.close()
