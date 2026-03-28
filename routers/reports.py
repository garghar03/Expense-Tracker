from __future__ import annotations

import calendar
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func

from auth import get_current_user
from database import get_db
from models import Budget, Transaction, User
from schemas import MonthlyReport, VendorBreakdown

router = APIRouter(prefix="/api/v1/reports", tags=["reports"])


@router.get("/monthly/{month}", response_model=MonthlyReport)
def monthly_report(
    month: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    year, mon = int(month[:4]), int(month[5:7])
    last_day = calendar.monthrange(year, mon)[1]
    start, end = date(year, mon, 1), date(year, mon, last_day)

    budget = (
        db.query(Budget)
        .filter(Budget.user_id == current_user.id, Budget.month == month)
        .first()
    )

    debits: float = (
        db.query(func.coalesce(func.sum(Transaction.amount), 0))
        .filter(
            Transaction.user_id == current_user.id,
            Transaction.transaction_type == "debit",
            Transaction.transaction_date.between(start, end),
        )
        .scalar()
    ) or 0.0

    credits: float = (
        db.query(func.coalesce(func.sum(Transaction.amount), 0))
        .filter(
            Transaction.user_id == current_user.id,
            Transaction.transaction_type == "credit",
            Transaction.transaction_date.between(start, end),
        )
        .scalar()
    ) or 0.0

    net_spend = round(debits - credits, 2)

    txn_count: int = (
        db.query(func.count(Transaction.id))
        .filter(
            Transaction.user_id == current_user.id,
            Transaction.transaction_date.between(start, end),
        )
        .scalar()
    ) or 0

    # Top vendors by debit spend
    top_rows = (
        db.query(Transaction.vendor, func.sum(Transaction.amount).label("total"), func.count(Transaction.id).label("cnt"))
        .filter(
            Transaction.user_id == current_user.id,
            Transaction.transaction_type == "debit",
            Transaction.transaction_date.between(start, end),
        )
        .group_by(Transaction.vendor)
        .order_by(func.sum(Transaction.amount).desc())
        .limit(10)
        .all()
    )
    top_vendors = [VendorBreakdown(label=r.vendor, total=round(r.total, 2), count=r.cnt) for r in top_rows]

    # By category
    cat_rows = (
        db.query(
            func.coalesce(Transaction.category, "Uncategorised").label("cat"),
            func.sum(Transaction.amount).label("total"),
            func.count(Transaction.id).label("cnt"),
        )
        .filter(
            Transaction.user_id == current_user.id,
            Transaction.transaction_type == "debit",
            Transaction.transaction_date.between(start, end),
        )
        .group_by("cat")
        .order_by(func.sum(Transaction.amount).desc())
        .all()
    )
    by_category = [VendorBreakdown(label=r.cat, total=round(r.total, 2), count=r.cnt) for r in cat_rows]

    total_budget = budget.total_budget if budget else None
    remaining = round(total_budget - net_spend, 2) if total_budget is not None else None
    over_budget = (net_spend > total_budget) if total_budget is not None else False
    over_by = round(net_spend - total_budget, 2) if (over_budget and total_budget is not None) else None

    return MonthlyReport(
        month=month,
        total_budget=total_budget,
        alert_threshold_percent=budget.alert_threshold_percent if budget else None,
        total_debits=round(debits, 2),
        total_credits=round(credits, 2),
        net_spend=net_spend,
        remaining_budget=remaining,
        over_budget=over_budget,
        over_by=over_by,
        transaction_count=txn_count,
        top_vendors=top_vendors,
        by_category=by_category,
    )
