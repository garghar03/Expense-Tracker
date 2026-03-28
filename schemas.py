from __future__ import annotations

from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class UserRegister(BaseModel):
    email: EmailStr
    display_name: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=8)
    whatsapp_number: Optional[str] = Field(None, max_length=30)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    id: int
    email: str
    display_name: str
    whatsapp_number: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class UserUpdate(BaseModel):
    display_name: Optional[str] = Field(None, min_length=1, max_length=100)
    whatsapp_number: Optional[str] = Field(None, max_length=30)
    password: Optional[str] = Field(None, min_length=8)


# ---------------------------------------------------------------------------
# Transactions
# ---------------------------------------------------------------------------

class TransactionCreate(BaseModel):
    transaction_date: date
    vendor: str = Field(..., min_length=1, max_length=255)
    place: Optional[str] = Field(None, max_length=255)
    amount: float = Field(..., gt=0)
    currency: str = Field(default="CAD", max_length=3)
    transaction_type: str = Field(..., pattern="^(debit|credit)$")
    category: Optional[str] = Field(None, max_length=100)
    source_type: str = Field(default="manual")


class TransactionUpdate(BaseModel):
    transaction_date: Optional[date] = None
    vendor: Optional[str] = Field(None, min_length=1, max_length=255)
    place: Optional[str] = Field(None, max_length=255)
    amount: Optional[float] = Field(None, gt=0)
    transaction_type: Optional[str] = Field(None, pattern="^(debit|credit)$")
    category: Optional[str] = Field(None, max_length=100)


class TransactionResponse(BaseModel):
    id: int
    source_type: str
    source_file_name: Optional[str]
    transaction_date: date
    posted_date: Optional[date]
    vendor: str
    place: Optional[str]
    amount: float
    currency: str
    transaction_type: str
    category: Optional[str]
    confidence: Optional[float]
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Upload Jobs
# ---------------------------------------------------------------------------

class UploadJobResponse(BaseModel):
    id: int
    file_name: str
    file_type: str
    status: str
    extracted_count: int
    error_message: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Budgets
# ---------------------------------------------------------------------------

class BudgetCreate(BaseModel):
    month: str = Field(..., pattern=r"^\d{4}-\d{2}$")
    total_budget: float = Field(..., gt=0)
    alert_threshold_percent: float = Field(default=100.0, ge=1.0, le=200.0)
    whatsapp_enabled: bool = True


class BudgetResponse(BaseModel):
    id: int
    month: str
    total_budget: float
    alert_threshold_percent: float
    whatsapp_enabled: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

class VendorBreakdown(BaseModel):
    label: str
    total: float
    count: int


class MonthlyReport(BaseModel):
    month: str
    total_budget: Optional[float]
    alert_threshold_percent: Optional[float]
    total_debits: float
    total_credits: float
    net_spend: float
    remaining_budget: Optional[float]
    over_budget: bool
    over_by: Optional[float]
    transaction_count: int
    top_vendors: List[VendorBreakdown]
    by_category: List[VendorBreakdown]


# ---------------------------------------------------------------------------
# Alert Logs
# ---------------------------------------------------------------------------

class AlertLogResponse(BaseModel):
    id: int
    month: str
    spent_amount: float
    budget_amount: float
    over_by: float
    whatsapp_status: str
    whatsapp_message_sid: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}
