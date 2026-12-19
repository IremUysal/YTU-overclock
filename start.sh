#!/usr/bin/env bash
# Kurar, arayüzü derler ve uygulamayı başlatır.
# Telefondan açmak için: HOST=0.0.0.0 ./start.sh
set -e
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r backend/requirements.txt
(cd frontend && npm ci --silent && npm run build --silent)
echo "Uygulama: http://localhost:${PORT:-8000}"
cd backend
exec ../.venv/bin/python -m uvicorn app.main:app --host "${HOST:-127.0.0.1}" --port "${PORT:-8000}" --log-level warning
