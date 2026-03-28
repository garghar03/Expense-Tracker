from __future__ import annotations

import os
import shutil
from datetime import date, datetime
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from auth import get_current_user
from config import get_settings
from database import get_db
from models import Transaction, UploadJob, User
from schemas import UploadJobResponse
from services.bill_ingestion import SUPPORTED_EXTENSIONS as BILL_EXTS
from services.statement_ingestion import extract_text_from_pdf, parse_csv_statement
from services.extraction_llm import extract_transactions_from_text
from services.budget_service import check_and_alert
from services.bill_ingestion import process_bill_image

router = APIRouter(prefix="/api/v1/uploads", tags=["uploads"])

STATEMENT_EXTS = {".csv", ".pdf"}


def _save_file(file: UploadFile, upload_dir: str) -> str:
    os.makedirs(upload_dir, exist_ok=True)
    dest = Path(upload_dir) / Path(file.filename or "upload").name
    with open(dest, "wb") as out:
        shutil.copyfileobj(file.file, out)
    return str(dest)


def _to_date(val: object) -> date | None:
    if val is None:
        return None
    if isinstance(val, date):
        return val
    s = str(val).strip()
    for fmt in ["%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%d-%b-%Y", "%m-%d-%Y"]:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


# ---------------------------------------------------------------------------
# Background processors
# ---------------------------------------------------------------------------

def _process_statement(
    job_id: int, file_path: str, file_name: str, ext: str, user_id: int
) -> None:
    from database import SessionLocal  # noqa: PLC0415

    db = SessionLocal()
    try:
        job = db.query(UploadJob).get(job_id)
        if not job:
            return
        job.status = "processing"
        db.commit()

        # Parse file
        if ext == ".csv":
            with open(file_path, "rb") as fh:
                raw_txns = parse_csv_statement(fh.read(), file_name)
        else:  # PDF
            with open(file_path, "rb") as fh:
                text = extract_text_from_pdf(fh.read())
            raw_txns = extract_transactions_from_text(text)

        inserted = 0
        months_seen: set[str] = set()

        for t in raw_txns:
            txn_date = _to_date(t.get("transaction_date"))
            if not txn_date:
                continue
            posted = _to_date(t.get("posted_date"))
            amount = float(t.get("amount") or 0)
            if amount <= 0:
                continue

            txn = Transaction(
                user_id=user_id,
                upload_job_id=job_id,
                source_type="statement",
                source_file_name=t.get("source_file_name", file_name),
                transaction_date=txn_date,
                posted_date=posted,
                vendor=str(t.get("vendor", "Unknown"))[:255],
                place=(str(t.get("place", "") or "")[:255]) or None,
                amount=round(amount, 2),
                currency=str(t.get("currency", "CAD"))[:3],
                transaction_type=str(t.get("transaction_type", "debit")),
                raw_text=t.get("raw_text"),
                confidence=t.get("confidence"),
            )
            db.add(txn)
            months_seen.add(txn_date.strftime("%Y-%m"))
            inserted += 1

        db.commit()
        job.status = "completed"
        job.extracted_count = inserted
        db.commit()

        # Post-insert budget check per impacted month
        user = db.query(User).get(user_id)
        if user:
            for month in months_seen:
                try:
                    check_and_alert(db, user, month)
                except Exception:
                    pass

    except Exception as exc:
        db.rollback()
        job = db.query(UploadJob).get(job_id)
        if job:
            job.status = "failed"
            job.error_message = str(exc)[:500]
            db.commit()
    finally:
        db.close()


def _process_bill(job_id: int, file_path: str, file_name: str, user_id: int) -> None:
    from database import SessionLocal  # noqa: PLC0415

    db = SessionLocal()
    try:
        job = db.query(UploadJob).get(job_id)
        if not job:
            return
        job.status = "processing"
        db.commit()

        data = process_bill_image(file_path, file_name)
        if not data:
            job.status = "failed"
            job.error_message = "Could not extract bill details from image"
            db.commit()
            return

        txn = Transaction(
            user_id=user_id,
            upload_job_id=job_id,
            source_type="bill",
            source_file_name=file_name,
            transaction_date=data["transaction_date"],
            vendor=data["vendor"],
            place=data.get("place"),
            amount=data["amount"],
            currency=data.get("currency", "CAD"),
            transaction_type="debit",
            raw_text=data.get("raw_text"),
            confidence=data.get("confidence"),
        )
        db.add(txn)
        db.commit()

        job.status = "completed"
        job.extracted_count = 1
        db.commit()

        user = db.query(User).get(user_id)
        if user:
            month = data["transaction_date"].strftime("%Y-%m")
            try:
                check_and_alert(db, user, month)
            except Exception:
                pass

    except Exception as exc:
        db.rollback()
        job = db.query(UploadJob).get(job_id)
        if job:
            job.status = "failed"
            job.error_message = str(exc)[:500]
            db.commit()
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/statements", response_model=UploadJobResponse, status_code=202)
async def upload_statement(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cfg = get_settings()
    ext = Path(file.filename or "").suffix.lower()
    if ext not in STATEMENT_EXTS:
        raise HTTPException(400, f"Unsupported file. Accepted: {', '.join(STATEMENT_EXTS)}")

    file_path = _save_file(file, cfg.upload_dir)
    job = UploadJob(
        user_id=current_user.id,
        file_name=file.filename,
        file_type=ext.lstrip("."),
        status="pending",
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    background_tasks.add_task(
        _process_statement, job.id, file_path, file.filename, ext, current_user.id
    )
    return job


@router.post("/bills", response_model=UploadJobResponse, status_code=202)
async def upload_bill(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cfg = get_settings()
    ext = Path(file.filename or "").suffix.lower()
    if ext not in BILL_EXTS:
        raise HTTPException(400, f"Unsupported image. Accepted: {', '.join(sorted(BILL_EXTS))}")

    file_path = _save_file(file, cfg.upload_dir)
    job = UploadJob(
        user_id=current_user.id,
        file_name=file.filename,
        file_type="image",
        status="pending",
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    background_tasks.add_task(
        _process_bill, job.id, file_path, file.filename, current_user.id
    )
    return job


@router.get("/jobs/{job_id}", response_model=UploadJobResponse)
def get_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = (
        db.query(UploadJob)
        .filter(UploadJob.id == job_id, UploadJob.user_id == current_user.id)
        .first()
    )
    if not job:
        raise HTTPException(404, "Upload job not found")
    return job


@router.get("/jobs", response_model=list[UploadJobResponse])
def list_jobs(
    skip: int = 0,
    limit: int = 20,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return (
        db.query(UploadJob)
        .filter(UploadJob.user_id == current_user.id)
        .order_by(UploadJob.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
