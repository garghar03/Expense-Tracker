from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from auth import get_current_user
from database import get_db
from models import Budget, User
from schemas import BudgetCreate, BudgetResponse

router = APIRouter(prefix="/api/v1/budgets", tags=["budgets"])


@router.post("", response_model=BudgetResponse, status_code=201)
def upsert_budget(
    payload: BudgetCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    existing = (
        db.query(Budget)
        .filter(Budget.user_id == current_user.id, Budget.month == payload.month)
        .first()
    )
    if existing:
        existing.total_budget = payload.total_budget
        existing.alert_threshold_percent = payload.alert_threshold_percent
        existing.whatsapp_enabled = payload.whatsapp_enabled
        db.commit()
        db.refresh(existing)
        return existing

    budget = Budget(
        user_id=current_user.id,
        month=payload.month,
        total_budget=payload.total_budget,
        alert_threshold_percent=payload.alert_threshold_percent,
        whatsapp_enabled=payload.whatsapp_enabled,
    )
    db.add(budget)
    db.commit()
    db.refresh(budget)
    return budget


@router.get("/{month}", response_model=BudgetResponse)
def get_budget(
    month: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    budget = (
        db.query(Budget)
        .filter(Budget.user_id == current_user.id, Budget.month == month)
        .first()
    )
    if not budget:
        raise HTTPException(404, f"No budget set for {month}")
    return budget


@router.get("", response_model=list[BudgetResponse])
def list_budgets(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return (
        db.query(Budget)
        .filter(Budget.user_id == current_user.id)
        .order_by(Budget.month.desc())
        .all()
    )


@router.delete("/{month}", status_code=204)
def delete_budget(
    month: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    budget = (
        db.query(Budget)
        .filter(Budget.user_id == current_user.id, Budget.month == month)
        .first()
    )
    if not budget:
        raise HTTPException(404, f"No budget found for {month}")
    db.delete(budget)
    db.commit()
