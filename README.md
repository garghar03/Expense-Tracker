# 💰 Personal Expense Tracker

A full-stack personal finance app that automatically extracts transactions from credit card statements (CSV/PDF) and receipt photos using AI, tracks monthly budgets, and sends over-limit alerts via WhatsApp.

---

## ✨ Features

| Feature | Details |
|---|---|
| **Statement Upload** | Upload CSV or PDF bank/credit card statements — transactions are extracted automatically |
| **Receipt Scanning** | Upload a bill or receipt photo — GPT-4o Vision reads the vendor, date and amount |
| **Multi-user Auth** | JWT-based login/register; each user's data is fully isolated |
| **Monthly Budgets** | Set a CAD budget per month with a configurable alert threshold (e.g. alert at 90%) |
| **WhatsApp Alerts** | Twilio sends a WhatsApp message when spending crosses the threshold — de-duplicated daily |
| **Daily Scheduler** | Background job (APScheduler) checks all budgets every day at 9 AM Toronto time |
| **Reports** | Monthly summary: total debits, credits, net spend, remaining budget, top 10 vendors, spend by category |
| **Manual Transactions** | Add, edit or delete individual transactions directly from the UI |
| **Dark-theme SPA** | Single-page app — no page reloads; all data fetched via authenticated REST API |

---

## 🏗️ Tech Stack

| Layer | Technology |
|---|---|
| **Backend** | [FastAPI](https://fastapi.tiangolo.com/) (Python 3.11+) |
| **Database** | SQLite via [SQLAlchemy 2](https://www.sqlalchemy.org/) (swap to Postgres via `DATABASE_URL`) |
| **Auth** | JWT Bearer tokens — `python-jose` + `passlib[bcrypt]` |
| **AI Extraction** | [OpenAI GPT-4o](https://platform.openai.com/) — text + vision |
| **PDF Parsing** | [PyMuPDF](https://pymupdf.readthedocs.io/) |
| **WhatsApp** | [Twilio API](https://www.twilio.com/whatsapp) |
| **Scheduler** | [APScheduler](https://apscheduler.readthedocs.io/) |
| **Frontend** | Vanilla JS SPA served by FastAPI + Jinja2 |

---

## 📁 Project Structure

```
personal-expense-tracker/
├── app.py                    # FastAPI entry-point, lifespan + router includes
├── auth.py                   # JWT helpers, get_current_user dependency
├── config.py                 # pydantic-settings (reads .env)
├── database.py               # SQLAlchemy engine, session, init_db()
├── models.py                 # ORM models: User, Transaction, Budget, AlertLog, UploadJob
├── schemas.py                # Pydantic v2 request/response schemas
├── requirements.txt
├── .env.example              # Copy to .env and fill in your keys
├── run_local.ps1             # One-click run (PowerShell)
├── run_local.bat             # One-click run (CMD)
├── routers/
│   ├── auth.py               # POST /register /login  GET/PATCH /me
│   ├── uploads.py            # POST /statements /bills  GET /jobs
│   ├── transactions.py       # Full CRUD + month/vendor/type filters
│   ├── budgets.py            # Upsert/list/delete budgets by month
│   ├── reports.py            # GET /monthly/{YYYY-MM} — summary report
│   └── alerts.py             # Alert log, manual trigger, test WhatsApp
├── services/
│   ├── extraction_llm.py     # GPT-4o text + vision extraction
│   ├── statement_ingestion.py# CSV auto-detect + PyMuPDF PDF extraction
│   ├── bill_ingestion.py     # Receipt image normalizer
│   ├── budget_service.py     # Net-spend calc + de-duplicated WhatsApp alert
│   ├── whatsapp_service.py   # Twilio message sender
│   └── scheduler.py          # APScheduler daily cron
├── templates/
│   └── index.html            # SPA — Dashboard, Transactions, Upload, Budgets, Settings
└── static/
    └── styles.css            # Dark theme
```

---

## 🚀 Getting Started

### Prerequisites

- Python 3.11+
- An [OpenAI API key](https://platform.openai.com/api-keys) (GPT-4o access)
- A [Twilio account](https://www.twilio.com/) with WhatsApp Sandbox enabled *(optional — only needed for alerts)*

### 1. Clone & set up environment

```bash
git clone https://github.com/garghar03/Expense-Tracker.git
cd Expense-Tracker

python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env`:

```env
SECRET_KEY=<generate with: python -c "import secrets; print(secrets.token_hex(32))">
OPENAI_API_KEY=sk-...

# Optional — for WhatsApp budget alerts:
TWILIO_ACCOUNT_SID=AC...
TWILIO_AUTH_TOKEN=...
TWILIO_WHATSAPP_FROM=whatsapp:+14155238886
```

### 3. Run

```powershell
# PowerShell
.\run_local.ps1
```

or:

```bash
uvicorn app:app --reload --host 127.0.0.1 --port 8002
```

Open **http://127.0.0.1:8002** in your browser.

---

## 🔌 API Reference

All endpoints are prefixed `/api/v1/`. Interactive docs available at **http://127.0.0.1:8002/docs**.

### Auth  `POST /api/v1/auth/`

| Method | Path | Description |
|---|---|---|
| POST | `/register` | Create account |
| POST | `/login` | Get JWT access token |
| GET | `/me` | Current user profile |
| PATCH | `/me` | Update name, WhatsApp number or password |

### Uploads  `POST /api/v1/uploads/`

| Method | Path | Description |
|---|---|---|
| POST | `/statements` | Upload CSV or PDF statement (async, returns job ID) |
| POST | `/bills` | Upload receipt image (async, returns job ID) |
| GET | `/jobs` | List upload jobs |
| GET | `/jobs/{id}` | Poll job status |

Accepted statement formats: `.csv`, `.pdf`  
Accepted bill formats: `.jpg`, `.jpeg`, `.png`, `.webp`, `.gif`, `.bmp`, `.tiff`

### Transactions  `/api/v1/transactions`

| Method | Path | Description |
|---|---|---|
| GET | `/` | List with optional filters: `month`, `source_type`, `transaction_type`, `vendor` |
| POST | `/` | Add a manual transaction |
| PATCH | `/{id}` | Edit a transaction |
| DELETE | `/{id}` | Delete a transaction |

### Budgets  `/api/v1/budgets`

| Method | Path | Description |
|---|---|---|
| POST | `/` | Create or update budget for a month |
| GET | `/` | List all budgets |
| GET | `/{month}` | Get budget for `YYYY-MM` |
| DELETE | `/{month}` | Delete budget |

### Reports  `/api/v1/reports`

| Method | Path | Description |
|---|---|---|
| GET | `/monthly/{month}` | Full summary: debits, credits, net spend, top vendors, by category |

### Alerts  `/api/v1/alerts`

| Method | Path | Description |
|---|---|---|
| GET | `/` | Alert history |
| POST | `/check/{month}` | Manually trigger budget check |
| POST | `/test-whatsapp` | Send a test WhatsApp to your configured number |

---

## 🏦 Supported CSV Statement Formats

The CSV parser auto-detects columns from common Canadian bank exports:

| Bank | Works? |
|---|---|
| TD Bank | ✅ |
| RBC | ✅ |
| Scotiabank | ✅ |
| CIBC | ✅ |
| BMO | ✅ |
| Any CSV with Date / Amount / Description columns | ✅ |

For PDF statements, text is extracted with PyMuPDF then parsed by GPT-4o — works with most machine-readable PDFs.

---

## 🔔 WhatsApp Alert Setup

1. Sign up at [twilio.com](https://www.twilio.com)
2. Go to **Console → Messaging → Try it out → Send a WhatsApp message**
3. Join the sandbox by sending the join code to `+1 415 523 8886`
4. Add your Twilio credentials to `.env`
5. Set your WhatsApp number in the app's **Settings** tab
6. Use **Settings → Send Test WhatsApp** to verify it works

Alerts fire when `net spend ≥ budget × (threshold / 100)`, at most once per day (re-alerts if spend grows by 10%+).

---

## 🔒 Security Notes

- `.env` is git-ignored — never commit real credentials
- Passwords are hashed with bcrypt
- JWT tokens expire after 24 hours
- All API endpoints (except `/register` and `/login`) require a valid Bearer token
- Each user can only read/write their own data

---

## 🛠️ Development

To use PostgreSQL instead of SQLite, set:

```env
DATABASE_URL=postgresql+psycopg2://user:password@localhost/expensedb
```

and install `psycopg2-binary`.

---

## 📄 License

MIT
