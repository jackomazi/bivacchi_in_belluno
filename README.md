# 🏔️ Bivacchi Veneto

**Esplora, consulta e gestisci i bivacchi delle montagne del Veneto.**

Bivacchi Veneto è un'applicazione web interattiva che permette di esplorare i bivacchi alpini attraverso una mappa geografica, consultare le relative informazioni e filtrare i risultati in base a diverse caratteristiche.

Il progetto nasce con l'obiettivo di raccogliere e organizzare informazioni sui bivacchi, rendendole facilmente accessibili attraverso un'interfaccia semplice e intuitiva.

🌐 **Demo:** [Bivacchi Veneto](https://bivacchi-in-belluno.vercel.app/)

---

## ✨ Funzionalità

- **Mappa interattiva:** visualizzazione geografica dei bivacchi tramite marker personalizzati.
- **Cartografia:** possibilità di alternare OpenTopoMap e OpenStreetMap.
- **Filtri avanzati:** ricerca per provincia, quota minima e massima e numero di posti letto.
- **Schede informative:** visualizzazione dei dettagli di ogni bivacco, tra cui nome, gruppo montuoso, comune, quota, posti letto, disponibilità di acqua e stato.
- **Gestione dei bivacchi:** possibilità di inserire nuovi bivacchi e modificare quelli esistenti.
- **Selezione geografica:** inserimento delle coordinate tramite selezione diretta sulla mappa.
- **Fonti informative:** associazione di URL alle informazioni dei singoli bivacchi.

## 🛠️ Tecnologie utilizzate

Il progetto adotta un'architettura full-stack, separando frontend, backend e livello di persistenza dei dati.

| Componente | Tecnologie |
|---|---|
| Frontend | Next.js 15, React 19, TypeScript |
| Styling | Tailwind CSS 4 |
| Mappe | Leaflet, OpenStreetMap, OpenTopoMap |
| Backend | Python, FastAPI, Pydantic |
| Database | SQLite, PostgreSQL |
| Data processing | Python, CSV, JSON |
| Testing | Pytest, FastAPI TestClient |
| Frontend deployment | Vercel |
| Backend deployment | Render |
| Database hosting | Supabase |

## 🏗️ Architettura

L'applicazione segue un'architettura client-server.

```text
                    UTENTE
                      |
                      v
             FRONTEND (Next.js)
             React + TypeScript
                      |
                 HTTP / REST
                      |
                      v
              BACKEND (FastAPI)
                      |
                      v
               DATABASE LAYER
                      |
             +--------+--------+
             |                 |
             v                 v
           SQLite          PostgreSQL
          (Local)          (Production)
```

Il frontend gestisce l'interfaccia utente, la mappa e i filtri di ricerca.

Il backend espone API REST per recuperare, inserire e aggiornare i dati dei bivacchi.

Il livello di persistenza supporta sia SQLite, utilizzato durante lo sviluppo locale, sia PostgreSQL, utilizzato nell'ambiente di produzione.

## 📂 Struttura del progetto

```text
bivacchi-veneto/
│
├── backend/
│   ├── main.py
│   ├── models.py
│   └── db.py
│
├── etl/
│   ├── load_csv_to_db.py
│   └── load_raw_to_db.py
│
├── data/
│   ├── bivacchi_manuali.csv
│   └── bivacchi.db
│
├── frontend/
│   └── src/
│       ├── app/
│       ├── components/
│       │   ├── BivacchiExplorer.tsx
│       │   ├── BivacchiMap.tsx
│       │   ├── FilterSidebar.tsx
│       │   ├── BivaccoDetailCard.tsx
│       │   └── BivaccoFormDrawer.tsx
│       ├── lib/
│       │   └── api.ts
│       └── types/
│           └── bivacco.ts
│
├── tests/
│   ├── test_main.py
│   └── test_load_csv_to_db.py
│
├── requirements.txt
├── start.sh
└── README.md
```

## 🔄 Data pipeline (ETL)

Il progetto include una pipeline ETL sviluppata in Python per importare i dati dei bivacchi da file CSV nel database.

Il processo è suddiviso in tre fasi:

1. **Extract:** lettura dei dati dal CSV sorgente.
2. **Transform:** normalizzazione dei valori, conversione dei tipi e validazione attraverso Pydantic.
3. **Load:** inserimento o aggiornamento dei record nel database.

La pipeline utilizza operazioni di UPSERT per aggiornare i record esistenti evitando duplicazioni.

Sono inoltre gestiti valori mancanti, coordinate geografiche, campi booleani e fonti informative.

## 🗄️ Modello dei dati

Ogni bivacco è rappresentato attraverso un insieme di attributi:

| Campo | Descrizione |
|---|---|
| `id` | Identificativo univoco |
| `nome` | Nome del bivacco |
| `gruppo_montuoso` | Gruppo montuoso di appartenenza |
| `comune` | Comune |
| `provincia` | Provincia |
| `quota_m` | Altitudine in metri |
| `posti_letto` | Numero di posti letto |
| `lat` | Latitudine |
| `lon` | Longitudine |
| `acqua_vicina` | Presenza di acqua nelle vicinanze |
| `stato` | Stato del bivacco |
| `note_accesso` | Informazioni sull'accesso |
| `fonti_url` | Fonti informative |

## 🔌 API REST

Il backend FastAPI espone i seguenti endpoint:

| Metodo | Endpoint | Descrizione |
|---|---|---|
| GET | `/health` | Verifica dello stato del backend |
| GET | `/bivacchi` | Recupero dei bivacchi con filtri opzionali |
| GET | `/bivacchi/{id}` | Recupero di un singolo bivacco |
| POST | `/bivacchi` | Inserimento di un nuovo bivacco |
| PUT | `/bivacchi/{id}` | Aggiornamento di un bivacco |

L'endpoint di ricerca supporta filtri per provincia, quota, posti letto e area geografica tramite bounding box.

La documentazione interattiva delle API è disponibile attraverso Swagger UI:

```text
http://localhost:8000/docs
```

## 🚀 Installazione e avvio locale

### Prerequisiti

- Python 3.11 o superiore
- Node.js e npm
- Git

### 1. Clonare il repository

```bash
git clone https://github.com/jackomazi/bivacchi_in_belluno.git

cd bivacchi_in_belluno/bivacchi-veneto
```

### 2. Configurare il backend

Creare e attivare un ambiente virtuale:

```bash
python -m venv .venv

source .venv/bin/activate
```

Su Windows:

```powershell
.venv\Scripts\activate
```

Installare le dipendenze:

```bash
pip install -r requirements.txt
```

### 3. Configurare il frontend

```bash
cd frontend
npm install
cd ..
```

Configurare le variabili d'ambiente necessarie, facendo riferimento alla configurazione prevista dal progetto.

In particolare, il frontend utilizza `NEXT_PUBLIC_API_BASE_URL` per individuare il backend.

### 4. Avviare l'applicazione

Dalla directory principale:

```bash
./start.sh
```

Lo script avvia i servizi necessari per l'esecuzione locale.

## 🧪 Testing

Il progetto utilizza Pytest per verificare il funzionamento delle API e della pipeline ETL.

Per eseguire i test:

```bash
pytest
```

La suite include test per:

- Endpoint REST e codici di risposta HTTP.
- Recupero e filtraggio dei bivacchi.
- Inserimento e aggiornamento dei record.
- Validazione dei dati importati.
- Operazioni di caricamento e aggiornamento nel database.
- Compatibilità tra SQLite e PostgreSQL.

## ☁️ Deployment

L'architettura di produzione prevede la separazione dei servizi:

| Servizio | Piattaforma |
|---|---|
| Frontend | Vercel |
| Backend API | Render |
| Database | Supabase (PostgreSQL) |

La configurazione permette di mantenere indipendenti frontend, backend e database, facilitando lo sviluppo e la manutenzione dell'applicazione.

## 🗺️ Obiettivo del progetto

Bivacchi Veneto nasce come progetto personale dedicato alla montagna e alla valorizzazione delle strutture alpine.

L'obiettivo è costruire un punto di riferimento digitale per escursionisti e appassionati, raccogliendo informazioni geografiche e descrittive sui bivacchi e rendendole consultabili attraverso una piattaforma accessibile.


## 🚧 Sviluppi futuri

Il progetto è in continua evoluzione. Le principali funzionalità pianificate sono:

### 👤 Autenticazione e gestione utenti
- Implementazione di un sistema di registrazione e login.
- Introduzione di ruoli e permessi differenziati tra utenti standard e amministratori.
- Gli utenti non autenticati e gli utenti standard potranno proporre modifiche, inserimenti o eliminazioni di bivacchi attraverso un sistema di richieste.
- Le richieste dovranno essere approvate da un amministratore prima di modificare i dati effettivamente pubblicati.
- Gli amministratori potranno inserire, modificare ed eliminare direttamente i bivacchi.

### 🗺️ Miglioramenti alla mappa e alla ricerca
- **Google Maps integration:** aggiunta di un campo dedicato al collegamento Google Maps per ogni bivacco, in modo da aprire direttamente il relativo punto di interesse anziché limitarsi a visualizzare le coordinate.
- **Ricerca per nome:** introduzione di una barra di ricerca che permetta di trovare rapidamente un bivacco digitandone il nome, oltre agli attuali filtri.

### 🌍 Internazionalizzazione ed espansione
- **Multilingua:** possibilità di passare dall'italiano all'inglese attraverso un selettore della lingua.
- **Espansione geografica:** ampliamento progressivo del database con l'inserimento di nuovi bivacchi e strutture situate in altre regioni italiane, oltre al Veneto.

### 🛠️ Gestione dei dati
- Implementazione di un sistema completo di eliminazione dei bivacchi.
- Introduzione di un workflow di revisione e approvazione delle modifiche proposte dagli utenti, per garantire qualità, coerenza e affidabilità delle informazioni.

