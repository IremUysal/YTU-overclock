#!/usr/bin/env bash
# Kurar ve uygulamayı başlatır. Yalnızca Python 3.9+ gerekir.
# Telefondan açmak için: HOST=0.0.0.0 bash start.sh
set -e
cd "$(dirname "$0")"
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null; then
  echo "Python 3.9 veya üstü gerekli: https://www.python.org/downloads/"; exit 1
fi
[ -x .venv/bin/python ] || python3 -m venv .venv
echo "Paketler hazırlanıyor, ilk seferde birkaç dakika sürebilir..."
.venv/bin/python -m pip install -q --disable-pip-version-check -r backend/requirements.txt
echo "Uygulama birkaç saniye içinde açılır: http://localhost:${PORT:-8000}"
echo "Durdurmak için Ctrl+C. Bu pencereyi kapatma."
cd backend
exec ../.venv/bin/python -m uvicorn app.main:app --host "${HOST:-127.0.0.1}" --port "${PORT:-8000}" --log-level warning
