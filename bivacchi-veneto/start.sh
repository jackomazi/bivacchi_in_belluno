#!/usr/bin/env bash
set -euo pipefail

# Root del progetto (cartella in cui si trova questo script)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

BACKEND_HOST="127.0.0.1"
BACKEND_PORT="8000"
FRONTEND_PORT="3000"
SYNC_ONLY=0
BACKEND_PID=""

usage() {
  cat <<EOF
Uso: ./start.sh [opzioni]

Opzioni:
  --sync-only   Sincronizza il database SQLite dal CSV senza avviare i server
  -h, --help    Mostra questo messaggio di aiuto
EOF
}

for arg in "$@"; do
  case "$arg" in
    --sync-only)
      SYNC_ONLY=1
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Opzione non riconosciuta: $arg" >&2
      usage
      exit 1
      ;;
  esac
done

cleanup() {
  if [[ -n "$BACKEND_PID" ]] && kill -0 "$BACKEND_PID" 2>/dev/null; then
    echo ""
    echo "[stop] Arresto backend FastAPI (PID $BACKEND_PID)..."
    kill "$BACKEND_PID" 2>/dev/null || true
    wait "$BACKEND_PID" 2>/dev/null || true
  fi
}

trap cleanup EXIT INT TERM

# 1. Individuazione/creazione ambiente virtuale Python (.venv)
resolve_python() {
  if [[ -x "$SCRIPT_DIR/.venv/Scripts/python.exe" ]]; then
    echo "$SCRIPT_DIR/.venv/Scripts/python.exe"
  elif [[ -x "$SCRIPT_DIR/.venv/bin/python" ]]; then
    echo "$SCRIPT_DIR/.venv/bin/python"
  else
    return 1
  fi
}

if ! PYTHON_BIN="$(resolve_python)"; then
  echo "[setup] Ambiente .venv non trovato. Creazione in corso..."
  if command -v python3 >/dev/null 2>&1; then
    python3 -m venv "$SCRIPT_DIR/.venv"
  elif command -v python >/dev/null 2>&1; then
    python -m venv "$SCRIPT_DIR/.venv"
  else
    echo "Errore: Python non trovato nel PATH." >&2
    exit 1
  fi

  PYTHON_BIN="$(resolve_python)"
  echo "[setup] Installazione dipendenze Python da requirements.txt..."
  "$PYTHON_BIN" -m pip install -r "$SCRIPT_DIR/requirements.txt"
fi

# 2. Sincronizzazione database SQLite (CSV -> ETL -> SQLite)
echo "[db] Sincronizzazione database SQLite..."
if [[ -f "$SCRIPT_DIR/data/raw/bivacchi_manuali.csv" ]]; then
  "$PYTHON_BIN" -m etl.load_csv_to_db
else
  echo "[db] CSV manuale non trovato, generazione dati mock..."
  "$PYTHON_BIN" -m etl.seed_mock_db
fi

if [[ "$SYNC_ONLY" -eq 1 ]]; then
  echo "[ok] Sincronizzazione completata."
  exit 0
fi

# 3. Verifica configurazione e dipendenze Frontend
if ! command -v npm >/dev/null 2>&1; then
  echo "Errore: npm non trovato nel PATH. Installa Node.js/npm per avviare il frontend." >&2
  exit 1
fi

if [[ ! -f "$SCRIPT_DIR/frontend/.env.local" ]] && [[ -f "$SCRIPT_DIR/frontend/.env.local.example" ]]; then
  echo "[frontend] Creazione frontend/.env.local da .env.local.example..."
  cp "$SCRIPT_DIR/frontend/.env.local.example" "$SCRIPT_DIR/frontend/.env.local"
fi

if [[ ! -d "$SCRIPT_DIR/frontend/node_modules" ]]; then
  echo "[frontend] Installazione pacchetti npm in frontend/..."
  (cd "$SCRIPT_DIR/frontend" && npm install)
fi

# 4. Avvio Backend FastAPI in background
echo "[backend] Avvio FastAPI su http://${BACKEND_HOST}:${BACKEND_PORT} ..."
"$PYTHON_BIN" -m uvicorn backend.main:app --reload --host "$BACKEND_HOST" --port "$BACKEND_PORT" &
BACKEND_PID=$!

# Attesa health check backend (max 15 secondi)
echo "[backend] Attesa avvio endpoint /health..."
BACKEND_READY=0
for _ in $(seq 1 15); do
  if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
    echo "Errore: il backend FastAPI si è arrestato inaspettatamente." >&2
    exit 1
  fi

  if "$PYTHON_BIN" -c "import urllib.request; urllib.request.urlopen('http://${BACKEND_HOST}:${BACKEND_PORT}/health', timeout=2)" >/dev/null 2>&1; then
    BACKEND_READY=1
    break
  fi
  sleep 1
done

if [[ "$BACKEND_READY" -ne 1 ]]; then
  echo "[avviso] Il backend non ha risposto entro 15s, proseguo comunque con l'avvio del frontend."
else
  echo "[backend] Pronto!"
fi

echo ""
echo "=================================================="
echo " Bivacchi Veneto avviato!"
echo " - Web App   : http://localhost:${FRONTEND_PORT}"
echo " - API Docs  : http://${BACKEND_HOST}:${BACKEND_PORT}/docs"
echo " - API Health: http://${BACKEND_HOST}:${BACKEND_PORT}/health"
echo " Premi Ctrl+C per fermare sia frontend che backend."
echo "=================================================="
echo ""

# 5. Avvio Frontend Next.js in foreground
cd "$SCRIPT_DIR/frontend"
npm run dev
