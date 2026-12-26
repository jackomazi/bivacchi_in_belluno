"""Applicazione FastAPI per le API dei bivacchi (SQLite / PostgreSQL)."""

from __future__ import annotations

import csv
import os
import sys
import threading
from pathlib import Path
from typing import Any, Iterator, Optional

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

# Assicura che la root del progetto sia nel sys.path anche eseguendo da backend/
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.db import (
    BIVACCHI_COLUMNS,
    DEFAULT_DB_PATH,
    SELECT_BIVACCHI_COLUMNS,
    DatabaseConnection,
    build_insert_sql,
    build_update_sql,
    get_database_url,
    get_db_error_types,
    get_db_path,
    open_db_connection,
    parse_bool_env,
    row_to_bivacco,
    serialize_bivacco_row,
)
from backend.models import Bivacco

DEFAULT_CSV_PATH = PROJECT_ROOT / "data" / "raw" / "bivacchi_manuali.csv"
CSV_COLUMNS = BIVACCHI_COLUMNS

_CSV_LOCK = threading.Lock()


def parse_cors_origins(raw: Optional[str] = None) -> list[str]:
    """Analizza CORS_ORIGINS separato da virgole; fallback a ['*'] se assente."""
    value = os.getenv("CORS_ORIGINS") if raw is None else raw
    if value is None or not value.strip():
        return ["*"]
    origins = [origin.strip() for origin in value.split(",") if origin.strip()]
    return origins or ["*"]


def get_cors_origins() -> list[str]:
    """Restituisce le origini CORS configurate tramite variabile d'ambiente."""
    return parse_cors_origins()


def get_csv_path() -> Path:
    """Restituisce il percorso del file CSV manuale configurato."""
    env_path = os.getenv("BIVACCHI_CSV_PATH")
    return Path(env_path) if env_path else DEFAULT_CSV_PATH


def is_read_only_mode() -> bool:
    """Indica se le operazioni di scrittura (POST/PUT) sono disabilitate."""
    return parse_bool_env("READ_ONLY_MODE", default=False)


def get_sync_csv_on_write(
    database_url: Optional[str] = Depends(get_database_url),
) -> bool:
    """Determina se sincronizzare il CSV dopo POST/PUT (sempre False su Postgres)."""
    if database_url is not None:
        return False
    return parse_bool_env("SYNC_CSV_ON_WRITE", default=True)


def get_db_connection(
    db_path: Path = Depends(get_db_path),
    database_url: Optional[str] = Depends(get_database_url),
) -> Iterator[DatabaseConnection]:
    """Apre una connessione SQLite o PostgreSQL per richiesta e la chiude al termine."""
    try:
        db = open_db_connection(
            db_path=db_path,
            database_url=database_url,
            require_existing_sqlite=True,
        )
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc
    except (ValueError, RuntimeError, *get_db_error_types()) as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Database non disponibile: {exc}",
        ) from exc

    try:
        yield db
    finally:
        db.close()


def _serialize_bivacco_csv_row(bivacco: Bivacco) -> list[str]:
    """Serializza un Bivacco nei campi CSV compatibili con load_csv_to_db.py."""
    acqua_str = (
        ""
        if bivacco.acqua_vicina is None
        else ("true" if bivacco.acqua_vicina else "false")
    )
    stato_str = (
        bivacco.stato.value
        if hasattr(bivacco.stato, "value")
        else str(bivacco.stato)
    )
    return [
        bivacco.id,
        bivacco.nome,
        bivacco.gruppo_montuoso,
        bivacco.comune,
        bivacco.provincia,
        str(bivacco.quota_m),
        "" if bivacco.posti_letto is None else str(bivacco.posti_letto),
        str(bivacco.lat),
        str(bivacco.lon),
        acqua_str,
        stato_str,
        "" if bivacco.note_accesso is None else bivacco.note_accesso,
        ";".join(str(url) for url in bivacco.fonti_url),
    ]


def _append_bivacco_to_csv(bivacco: Bivacco, csv_path: Path) -> None:
    """Appende il bivacco al CSV manuale in formato compatibile con load_csv_to_db.py."""
    row = _serialize_bivacco_csv_row(bivacco)

    with _CSV_LOCK:
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        needs_header = not csv_path.exists() or csv_path.stat().st_size == 0
        needs_leading_newline = False
        if not needs_header:
            with csv_path.open("rb") as fh:
                fh.seek(-1, os.SEEK_END)
                needs_leading_newline = fh.read(1) not in (b"\n", b"\r")

        with csv_path.open("a", encoding="utf-8", newline="") as fh:
            if needs_leading_newline:
                fh.write("\n")
            writer = csv.writer(fh, lineterminator="\n")
            if needs_header:
                writer.writerow(CSV_COLUMNS)
            writer.writerow(row)


def _upsert_bivacco_in_csv(bivacco: Bivacco, csv_path: Path) -> None:
    """Aggiorna la riga corrispondente nel CSV manuale o la aggiunge se assente."""
    new_row = _serialize_bivacco_csv_row(bivacco)
    row_by_col = dict(zip(CSV_COLUMNS, new_row))

    with _CSV_LOCK:
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        if not csv_path.exists() or csv_path.stat().st_size == 0:
            with csv_path.open("w", encoding="utf-8", newline="") as fh:
                writer = csv.writer(fh, lineterminator="\n")
                writer.writerow(CSV_COLUMNS)
                writer.writerow(new_row)
            return

        with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.reader(fh))

        if not rows:
            rows = [list(CSV_COLUMNS), new_row]
        else:
            header = [col.strip() for col in rows[0]]
            id_idx = header.index("id") if "id" in header else 0
            formatted_row = (
                [row_by_col.get(col, "") for col in header]
                if set(CSV_COLUMNS).issubset(header)
                else new_row
            )

            updated = False
            for idx in range(1, len(rows)):
                existing = rows[idx]
                if len(existing) > id_idx and existing[id_idx].strip() == bivacco.id:
                    rows[idx] = formatted_row
                    updated = True
                    break
            if not updated:
                rows.append(formatted_row)

        with csv_path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh, lineterminator="\n")
            writer.writerows(rows)


def _parse_bbox(bbox: str) -> tuple[float, float, float, float]:
    """Valida e converte la stringa bbox 'min_lon,min_lat,max_lon,max_lat'."""
    parts = [part.strip() for part in bbox.split(",")]
    if len(parts) != 4:
        raise HTTPException(
            status_code=422,
            detail="Il parametro bbox deve avere formato 'min_lon,min_lat,max_lon,max_lat'.",
        )

    try:
        min_lon, min_lat, max_lon, max_lat = (float(part) for part in parts)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail="I valori del parametro bbox devono essere numeri validi.",
        ) from exc

    if not (-180.0 <= min_lon <= 180.0 and -180.0 <= max_lon <= 180.0):
        raise HTTPException(
            status_code=422,
            detail="Le longitudini in bbox devono essere comprese tra -180 e 180.",
        )
    if not (-90.0 <= min_lat <= 90.0 and -90.0 <= max_lat <= 90.0):
        raise HTTPException(
            status_code=422,
            detail="Le latitudini in bbox devono essere comprese tra -90 e 90.",
        )
    if min_lon > max_lon:
        raise HTTPException(
            status_code=422,
            detail="In bbox min_lon non può essere maggiore di max_lon.",
        )
    if min_lat > max_lat:
        raise HTTPException(
            status_code=422,
            detail="In bbox min_lat non può essere maggiore di max_lat.",
        )

    return min_lon, min_lat, max_lon, max_lat


def _resolve_bbox_bounds(
    bbox: Optional[str],
    min_lat: Optional[float],
    max_lat: Optional[float],
    min_lon: Optional[float],
    max_lon: Optional[float],
) -> tuple[Optional[float], Optional[float], Optional[float], Optional[float]]:
    """Risolve e valida i limiti geografici da bbox o dai parametri singoli."""
    has_individual = any(
        value is not None for value in (min_lat, max_lat, min_lon, max_lon)
    )
    if bbox is not None:
        if has_individual:
            raise HTTPException(
                status_code=422,
                detail="Specificare 'bbox' oppure i parametri min_lat/max_lat/min_lon/max_lon, non entrambi.",
            )
        b_min_lon, b_min_lat, b_max_lon, b_max_lat = _parse_bbox(bbox)
        return b_min_lat, b_max_lat, b_min_lon, b_max_lon

    if min_lat is not None and max_lat is not None and min_lat > max_lat:
        raise HTTPException(
            status_code=422,
            detail="min_lat non può essere maggiore di max_lat.",
        )
    if min_lon is not None and max_lon is not None and min_lon > max_lon:
        raise HTTPException(
            status_code=422,
            detail="min_lon non può essere maggiore di max_lon.",
        )

    return min_lat, max_lat, min_lon, max_lon


def create_app() -> FastAPI:
    """Costruisce e configura l'istanza FastAPI leggendo le variabili d'ambiente."""
    application = FastAPI(
        title="Bivacchi Veneto API",
        description=(
            "API REST per la consultazione dei bivacchi alpini del Triveneto "
            "(Veneto, Trentino-Alto Adige e Friuli-Venezia Giulia)."
        ),
        version="0.1.0",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=get_cors_origins(),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "OPTIONS"],
        allow_headers=["*"],
    )

    @application.get("/health", tags=["sistema"])
    def health_check() -> dict[str, str]:
        """Verifica lo stato dell'applicazione."""
        return {"status": "ok"}

    @application.get("/bivacchi", response_model=list[Bivacco], tags=["bivacchi"])
    def list_bivacchi(
        provincia: Optional[str] = Query(
            default=None,
            min_length=2,
            max_length=2,
            pattern=r"^[A-Za-z]{2}$",
            description="Sigla della provincia a 2 lettere (es. BL, VI, TV, VR, TN, BZ, PN, UD).",
        ),
        quota_min: Optional[int] = Query(
            default=None,
            ge=0,
            le=4000,
            description="Altitudine minima in metri sul livello del mare.",
        ),
        quota_max: Optional[int] = Query(
            default=None,
            ge=0,
            le=4000,
            description="Altitudine massima in metri sul livello del mare.",
        ),
        posti_letto_min: Optional[int] = Query(
            default=None,
            ge=0,
            le=100,
            description="Numero minimo di posti letto disponibili.",
        ),
        min_lat: Optional[float] = Query(
            default=None,
            ge=-90.0,
            le=90.0,
            description="Latitudine minima del bounding box (Sud).",
        ),
        max_lat: Optional[float] = Query(
            default=None,
            ge=-90.0,
            le=90.0,
            description="Latitudine massima del bounding box (Nord).",
        ),
        min_lon: Optional[float] = Query(
            default=None,
            ge=-180.0,
            le=180.0,
            description="Longitudine minima del bounding box (Ovest).",
        ),
        max_lon: Optional[float] = Query(
            default=None,
            ge=-180.0,
            le=180.0,
            description="Longitudine massima del bounding box (Est).",
        ),
        bbox: Optional[str] = Query(
            default=None,
            description="Bounding box geografico nel formato 'min_lon,min_lat,max_lon,max_lat'.",
        ),
        db: DatabaseConnection = Depends(get_db_connection),
    ) -> list[Bivacco]:
        """Restituisce la lista dei bivacchi filtrata per i parametri specificati."""
        if quota_min is not None and quota_max is not None and quota_min > quota_max:
            raise HTTPException(
                status_code=422,
                detail="quota_min non può essere maggiore di quota_max.",
            )

        eff_min_lat, eff_max_lat, eff_min_lon, eff_max_lon = _resolve_bbox_bounds(
            bbox=bbox,
            min_lat=min_lat,
            max_lat=max_lat,
            min_lon=min_lon,
            max_lon=max_lon,
        )

        conditions: list[str] = []
        params: list[Any] = []

        if provincia is not None:
            conditions.append("UPPER(provincia) = ?")
            params.append(provincia.strip().upper())
        if quota_min is not None:
            conditions.append("quota_m >= ?")
            params.append(quota_min)
        if quota_max is not None:
            conditions.append("quota_m <= ?")
            params.append(quota_max)
        if posti_letto_min is not None:
            conditions.append("posti_letto >= ?")
            params.append(posti_letto_min)
        if eff_min_lat is not None:
            conditions.append("lat >= ?")
            params.append(eff_min_lat)
        if eff_max_lat is not None:
            conditions.append("lat <= ?")
            params.append(eff_max_lat)
        if eff_min_lon is not None:
            conditions.append("lon >= ?")
            params.append(eff_min_lon)
        if eff_max_lon is not None:
            conditions.append("lon <= ?")
            params.append(eff_max_lon)

        query = f"SELECT {SELECT_BIVACCHI_COLUMNS} FROM bivacchi"
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY nome ASC"

        rows = db.execute(query, params).fetchall()
        return [row_to_bivacco(row) for row in rows]

    @application.post(
        "/bivacchi",
        response_model=Bivacco,
        status_code=201,
        tags=["bivacchi"],
    )
    def create_bivacco(
        bivacco: Bivacco,
        db: DatabaseConnection = Depends(get_db_connection),
        csv_path: Path = Depends(get_csv_path),
        sync_csv: bool = Depends(get_sync_csv_on_write),
        read_only: bool = Depends(is_read_only_mode),
    ) -> Bivacco:
        """Crea un nuovo bivacco nel database e, se abilitato, lo appende al CSV."""
        if read_only:
            raise HTTPException(
                status_code=403,
                detail="API in modalità sola lettura.",
            )

        try:
            db.execute(
                build_insert_sql(is_postgres=db.is_postgres),
                serialize_bivacco_row(bivacco, is_postgres=db.is_postgres),
            )
            db.commit()
        except db.integrity_error_types as exc:
            db.rollback()
            raise HTTPException(
                status_code=409,
                detail=f"Bivacco '{bivacco.id}' già esistente.",
            ) from exc

        if sync_csv:
            _append_bivacco_to_csv(bivacco, csv_path)

        row = db.execute(
            f"SELECT {SELECT_BIVACCHI_COLUMNS} FROM bivacchi WHERE id = ?",
            (bivacco.id,),
        ).fetchone()
        return row_to_bivacco(row) if row is not None else bivacco

    @application.put(
        "/bivacchi/{bivacco_id}",
        response_model=Bivacco,
        status_code=200,
        tags=["bivacchi"],
    )
    def update_bivacco(
        bivacco_id: str,
        bivacco: Bivacco,
        db: DatabaseConnection = Depends(get_db_connection),
        csv_path: Path = Depends(get_csv_path),
        sync_csv: bool = Depends(get_sync_csv_on_write),
        read_only: bool = Depends(is_read_only_mode),
    ) -> Bivacco:
        """Aggiorna un bivacco esistente nel database e, se abilitato, nel CSV."""
        if read_only:
            raise HTTPException(
                status_code=403,
                detail="API in modalità sola lettura.",
            )

        if bivacco.id != bivacco_id:
            raise HTTPException(
                status_code=400,
                detail="L'id nel body deve corrispondere a quello nell'URL.",
            )

        serialized = serialize_bivacco_row(bivacco, is_postgres=db.is_postgres)
        cursor = db.execute(
            build_update_sql(is_postgres=db.is_postgres),
            (*serialized[1:], bivacco_id),
        )
        if cursor.rowcount == 0:
            db.rollback()
            raise HTTPException(
                status_code=404,
                detail=f"Bivacco '{bivacco_id}' non trovato.",
            )

        db.commit()
        if sync_csv:
            _upsert_bivacco_in_csv(bivacco, csv_path)

        row = db.execute(
            f"SELECT {SELECT_BIVACCHI_COLUMNS} FROM bivacchi WHERE id = ?",
            (bivacco_id,),
        ).fetchone()
        return row_to_bivacco(row) if row is not None else bivacco

    @application.get("/bivacchi/{bivacco_id}", response_model=Bivacco, tags=["bivacchi"])
    def get_bivacco(
        bivacco_id: str,
        db: DatabaseConnection = Depends(get_db_connection),
    ) -> Bivacco:
        """Restituisce il dettaglio di un singolo bivacco per ID."""
        row = db.execute(
            f"SELECT {SELECT_BIVACCHI_COLUMNS} FROM bivacchi WHERE id = ?",
            (bivacco_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(
                status_code=404,
                detail=f"Bivacco '{bivacco_id}' non trovato.",
            )
        return row_to_bivacco(row)

    return application


app = create_app()
