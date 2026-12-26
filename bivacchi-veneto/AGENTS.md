# Regole del Progetto: Bivacchi Veneto

## Stack Tecnologico
- **Lingua:** Python 3.11+ per data engineering e backend; TypeScript + React (Next.js) per il frontend.
- **Database:** PostgreSQL su Supabase in produzione (via `DATABASE_URL` e `psycopg` v3); SQLite locale (`data/processed/bivacchi.db`) in sviluppo quando `DATABASE_URL` non è impostata.
- **Backend:** FastAPI + Pydantic (deploy gratuito su Render).
- **ETL / Dati:** File CSV gestito manualmente (`data/raw/bivacchi_manuali.csv`) importato tramite `etl/load_csv_to_db.py`.
- **Mappa:** MapLibre GL o Leaflet con tile OpenTopoMap.

## Convenzioni
- Tutti i dati normalizzati devono rispettare lo schema definito in `backend/models.py`.
- **Unica fonte di verità in produzione:** in produzione **Supabase (PostgreSQL)** è l'unica fonte di verità; le operazioni API (`POST`/`PUT`) non scrivono su `data/raw/bivacchi_manuali.csv` (`SYNC_CSV_ON_WRITE=false` automatico quando `DATABASE_URL` è impostata).
- Il file `data/raw/bivacchi_manuali.csv` funge da **import iniziale (seed)** verso Supabase e da sorgente dati per lo sviluppo locale su SQLite (`python -m etl.load_csv_to_db`).
- L'ETL supporta upsert idempotente di default (`ON CONFLICT (id) DO UPDATE`) e il flag opzionale `--skip-existing` (`ON CONFLICT (id) DO NOTHING`) per importare eventuali nuovi bivacchi dal CSV senza sovrascrivere i record già modificati su Supabase.
- In locale senza `DATABASE_URL`, il database SQLite pulito va generato in `data/processed/bivacchi.db`.

## Protocollo di Auto-Debug e Verifica
- **Ciclo chiuso (Run -> Fix -> Verify):** Non dichiarare mai un task completato dopo aver solo scritto il codice. Esegui sempre lo script o i test per verificarlo.
- **Gestione autonoma degli errori:** Se un comando o un test fallisce:
  1. Leggi l'intero messaggio di errore e individua la causa radice (non applicare palliativi).
  2. Correggi il codice o la configurazione.
  3. Riesegui la verifica.
- **Limite tentativi (Anti-loop):** Ripeti il ciclo di debug autonomo al massimo **3 volte** per lo stesso errore. Se dopo 3 tentativi il problema persiste (es. blocco di rete, API esterna offline), fermati e riassumi cosa hai provato e qual è l'errore esatto.
- **Regole ambiente Windows:**
  - Esegui sempre pytest e moduli Python tramite `.venv\Scripts\python.exe -m <modulo>` (mai chiamare direttamente `.exe` in `Scripts/` senza `-m`).
  - Imposta sempre un `timeout` esplicito (max 20-25 secondi) su qualsiasi chiamata HTTP/di rete.
  - Non concatenare comandi in PowerShell con `;` se il secondo dipende dal successo del primo; usa istruzioni separate o verifica `$LASTEXITCODE`.