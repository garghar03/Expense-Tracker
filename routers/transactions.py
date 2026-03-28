from __future__ import annotations

import calendar
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from auth import get_current_user
from database import get_db
from models import Transaction, User
from schemas import TransactionCreate, TransactionResponse, TransactionUpdate
from services.budget_service import check_and_alert

router = APIRouter(prefix="/api/v1/transactions", tags=["transactions"])


@router.get("", response_model=list[TransactionResponse])
def list_transactions(
    month: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}$"),
    source_type: Optional[str] = None,
    transaction_type: Optional[str] = None,
    vendor: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Transaction).filter(Transaction.user_id == current_user.id)

    if month:
        year, mon = int(month[:4]), int(month[5:7])
        last_day = calendar.monthrange(year, mon)[1]
        start, end = date(year, mon, 1), date(year, mon, last_day)
        q = q.filter(Transaction.transaction_date.between(start, end))

    if source_type:
        q = q.filter(Transaction.source_type == source_type)
    if transaction_type:
        q = q.filter(Transaction.transaction_type == transaction_type)
    if vendor:
        q = q.filter(Transaction.vendor.ilike(f"%{vendor}%"))

    return (
        q.order_by(Transaction.transaction_date.desc(), Transaction.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.post("", response_model=TransactionResponse, status_code=201)
def create_transaction(
    payload: TransactionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    txn = Transaction(
        user_id=current_user.id,
        source_type=payload.source_type,
        transaction_date=payload.transaction_date,
        vendor=payload.vendor,
        place=payload.place,
        amount=payload.amount,
        currency=payload.currency,
        transaction_type=payload.transaction_type,
        category=payload.category,
    )
    db.add(txn)
    db.commit()
    db.refresh(txn)

    # Check budget after manual entry
    month = txn.transaction_date.strftime("%Y-%m")
    try:
        check_and_alert(db, current_user, month)
    except Exception:
        pass

    return txn


@router.patch("/{txn_id}", response_model=TransactionResponse)
def update_transaction(
    txn_id: int,
    payload: TransactionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    txn = (
        db.query(Transaction)
        .filter(Transaction.id == txn_id, Transaction.user_id == current_user.id)
        .first()
    )
    if not txn:
        raise HTTPException(404, "Transaction not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(txn, field, value)

    db.commit()
    db.refresh(txn)
    return txn


@router.delete("/{txn_id}", status_code=204)
def delete_transaction(
    txn_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    txn = (
        db.query(Transaction)
        .filter(Transaction.id == txn_id, Transaction.user_id == current_user.id)
        .first()
    )
    if not txn:
        raise HTTPException(404, "Transaction not found")
    db.delete(txn)
    db.commit()
