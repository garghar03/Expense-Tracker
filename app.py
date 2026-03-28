"""Personal Expense Tracker – FastAPI application entry-point."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from config import get_settings
from database import init_db
from routers import auth, uploads, transactions, budgets, reports, alerts
from services.scheduler import start_scheduler, stop_scheduler

BASE_DIR = Path(__file__).parent


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    cfg = get_settings()
    start_scheduler(cfg.daily_check_hour, cfg.daily_check_minute)
    try:
        yield
    finally:
        stop_scheduler()

app = FastAPI(
    title="Personal Expense Tracker",
    description="Track expenses from credit card statements and bill images with budget alerts.",
    version="1.0.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

# Include all API routers
app.include_router(auth.router)
app.include_router(uploads.router)
app.include_router(transactions.router)
app.include_router(budgets.router)
app.include_router(reports.router)
app.include_router(alerts.router)


@app.get("/", response_class=HTMLResponse)
async def root(request: Request) -> HTMLResponse:
    return templates.TemplateResponse("index.html", {"request": request})
