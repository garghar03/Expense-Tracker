Set-Location $PSScriptRoot
$venv = Join-Path (Split-Path $PSScriptRoot) ".venv\Scripts\Activate.ps1"
if (Test-Path $venv) { & $venv }
pip install -r requirements.txt --quiet
uvicorn app:app --reload --host 127.0.0.1 --port 8002
