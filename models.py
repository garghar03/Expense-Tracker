from __future__ import annotations

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    display_name = Column(String(100), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    # WhatsApp destination, e.g. "whatsapp:+14165551234"
    whatsapp_number = Column(String(30), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())

    transactions = relationship("Transaction", back_populates="user", cascade="all, delete-orphan")
    budgets = relationship("Budget", back_populates="user", cascade="all, delete-orphan")
    alert_logs = relationship("AlertLog", back_populates="user", cascade="all, delete-orphan")
    upload_jobs = relationship("UploadJob", back_populates="user", cascade="all, delete-orphan")


class UploadJob(Base):
    __tablename__ = "upload_jobs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    file_name = Column(String(255), nullable=False)
    file_type = Column(String(20), nullable=False)   # csv | pdf | image
    status = Column(String(20), default="pending")   # pending | processing | completed | failed
    extracted_count = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    user = relationship("User", back_populates="upload_jobs")
    transactions = relationship("Transaction", back_populates="upload_job")


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    upload_job_id = Column(Integer, ForeignKey("upload_jobs.id"), nullable=True)
    source_type = Column(String(20), nullable=False)    # statement | bill | manual
    source_file_name = Column(String(255), nullable=True)
    transaction_date = Column(Date, nullable=False, index=True)
    posted_date = Column(Date, nullable=True)
    vendor = Column(String(255), nullable=False)
    place = Column(String(255), nullable=True)
    amount = Column(Float, nullable=False)              # always positive
    currency = Column(String(3), default="CAD")
    transaction_type = Column(String(10), nullable=False)  # debit | credit
    category = Column(String(100), nullable=True)
    raw_text = Column(Text, nullable=True)
    confidence = Column(Float, nullable=True)           # 0.0–1.0
    created_at = Column(DateTime, server_default=func.now())

    user = relationship("User", back_populates="transactions")
    upload_job = relationship("UploadJob", back_populates="transactions")


class Budget(Base):
    __tablename__ = "budgets"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    month = Column(String(7), nullable=False, index=True)   # YYYY-MM
    total_budget = Column(Float, nullable=False)            # CAD
    # alert fires when net_spend >= total_budget * (threshold / 100)
    alert_threshold_percent = Column(Float, default=100.0)
    whatsapp_enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())

    user = relationship("User", back_populates="budgets")


class AlertLog(Base):
    __tablename__ = "alert_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    month = Column(String(7), nullable=False)
    spent_amount = Column(Float, nullable=False)
    budget_amount = Column(Float, nullable=False)
    over_by = Column(Float, nullable=False)
    whatsapp_status = Column(String(20), nullable=False)   # sent | failed | skipped
    whatsapp_message_sid = Column(String(100), nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    user = relationship("User", back_populates="alert_logs")
