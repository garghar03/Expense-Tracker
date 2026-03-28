@echo off
cd /d "%~dp0"
call ..\..\.venv\Scripts\activate.bat 2>nul
pip install -r requirements.txt --quiet
uvicorn app:app --reload --host 127.0.0.1 --port 8002
