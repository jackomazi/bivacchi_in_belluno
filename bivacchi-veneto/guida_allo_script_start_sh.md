# Guida allo script `start.sh`

Questo documento descrive il funzionamento, le modalità di avvio e gli indirizzi di riferimento dello script `start.sh` per l'esecuzione del progetto.

## Cosa fa lo script

1. **Ambiente Python**: utilizza `.venv/Scripts/python.exe` (Git Bash/Windows) oppure `.venv/bin/python` (WSL/Linux/macOS); se la cartella `.venv` manca, la crea e installa le dipendenze da `requirements.txt`.

2. **Sincronizzazione DB**: esegue `python -m etl.load_csv_to_db` per importare `bivacchi_manuali.csv` in `bivacchi.db` (con fallback a `etl.seed_mock_db` nel caso in cui il file CSV non esistesse).

3. **Configurazione Frontend**: crea `frontend/.env.local` a partire da `.env.local.example` se assente e installa `node_modules` se mancante.

4. **Avvio servizi**: avvia FastAPI in background, attende fino a 15 secondi la risposta dell'endpoint `/health` e poi avvia Next.js (`npm run dev`). Premendo `Ctrl+C`, lo script arresta automaticamente anche il backend.

## Come lanciarlo

Esegui i comandi da **Git Bash** o **WSL** posizionandoti nella root del progetto:

* **Avvio completo** (sync DB + backend + frontend):

  ```
  ./start.sh
  
  ```

* **Solo sincronizzazione DB**:

  ```
  ./start.sh --sync-only
  
  ```

## Indirizzi da aprire

* **Web App**: http://localhost:3000

* **API Docs (Swagger)**: http://127.0.0.1:8000/docs

* **Health check**: http://127.0.0.1:8000/health