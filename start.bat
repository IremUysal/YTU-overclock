@echo off
rem Telefondan acmak icin once: set HOST=0.0.0.0
cd /d "%~dp0"
if not defined HOST set HOST=127.0.0.1
if not defined PORT set PORT=8000
if not exist .venv python -m venv .venv || exit /b 1
echo Paketler hazirlaniyor, ilk seferde birkac dakika surebilir...
.venv\Scripts\python -m pip install -q --disable-pip-version-check -r backend\requirements.txt || exit /b 1
echo Uygulama birkac saniye icinde acilir: http://localhost:%PORT%
cd backend
..\.venv\Scripts\python -m uvicorn app.main:app --host %HOST% --port %PORT% --log-level warning
