# Regole del Progetto: Bivacchi Veneto

## Stack Tecnologico
- **Lingua:** Python 3.11+ per data engineering e backend; TypeScript + React (Next.js) per il frontend.
- **Database:** SQLite con SpatiaLite (o GeoJSON/SQLite semplice in fase iniziale) per zero configurazione.
- **Backend:** FastAPI + Pydantic.
- **ETL / Dati:** File CSV gestito manualmente (`data/raw/bivacchi_manuali.csv`) importato tramite `etl/load_csv_to_db.py`.
- **Mappa:** MapLibre GL o Leaflet con tile OpenTopoMap.

## Convenzioni
- Tutti i dati normalizzati devono rispettare lo schema definito in `backend/models.py`.
- La sorgente dati gestita manualmente è `data/raw/bivacchi_manuali.csv` (flusso CSV -> ETL -> SQLite tramite `python -m etl.load_csv_to_db`).
- Il database pulito va generato in `data/processed/bivacchi.db` tramite upsert idempotente (`INSERT ... ON CONFLICT(id) DO UPDATE`).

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