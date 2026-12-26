"""Helper condiviso per connessione, schema e query dual-mode (SQLite / PostgreSQL)."""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence

from backend.models import Bivacco

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "processed" / "bivacchi.db"

BIVACCHI_COLUMNS: tuple[str, ...] = (
    "id",
    "nome",
    "gruppo_montuoso",
    "comune",
    "provincia",
    "quota_m",
    "posti_letto",
    "lat",
    "lon",
    "acqua_vicina",
    "stato",
    "note_accesso",
    "fonti_url",
)

SELECT_BIVACCHI_COLUMNS = ", ".join(BIVACCHI_COLUMNS)

SQLITE_CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS bivacchi (
    id TEXT PRIMARY KEY,
    nome TEXT NOT NULL,
    gruppo_montuoso TEXT NOT NULL,
    comune TEXT NOT NULL,
    provincia TEXT NOT NULL,
    quota_m INTEGER NOT NULL,
    posti_letto INTEGER,
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    acqua_vicina INTEGER CHECK (acqua_vicina IN (0, 1) OR acqua_vicina IS NULL),
    stato TEXT NOT NULL,
    note_accesso TEXT,
    fonti_url TEXT NOT NULL
);
"""

POSTGRES_CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS bivacchi (
    id TEXT PRIMARY KEY,
    nome TEXT NOT NULL,
    gruppo_montuoso TEXT NOT NULL,
    comune TEXT NOT NULL,
    provincia TEXT NOT NULL,
    quota_m INTEGER NOT NULL,
    posti_letto INTEGER,
    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,
    acqua_vicina BOOLEAN,
    stato TEXT NOT NULL,
    note_accesso TEXT,
    fonti_url JSONB NOT NULL DEFAULT '[]'::jsonb
);
"""

_BOOL_TRUE = frozenset({"1", "true", "yes", "on", "si", "sì"})
_BOOL_FALSE = frozenset({"0", "false", "no", "off"})


def parse_bool_env(name: str, default: bool) -> bool:
    """Legge una variabile d'ambiente booleana con valore di fallback."""
    raw = os.getenv(name)
    if raw is None:
        return default
    cleaned = raw.strip().lower()
    if not cleaned:
        return default
    if cleaned in _BOOL_TRUE:
        return True
    if cleaned in _BOOL_FALSE:
        return False
    return default


def normalize_database_url(url: Optional[str]) -> Optional[str]:
    """Normalizza DATABASE_URL convertendo 'postgres://' in 'postgresql://'."""
    if url is None:
        return None
    cleaned = url.strip()
    if not cleaned:
        return None
    if cleaned.startswith("postgres://"):
        cleaned = "postgresql://" + cleaned[len("postgres://") :]
    if not cleaned.startswith("postgresql://"):
        raise ValueError(
            "DATABASE_URL deve iniziare con 'postgres://' o 'postgresql://'."
        )
    return cleaned


def get_database_url() -> Optional[str]:
    """Restituisce DATABASE_URL normalizzata se configurata, altrimenti None."""
    return normalize_database_url(os.getenv("DATABASE_URL"))


def is_postgres_enabled(database_url: Optional[str] = None) -> bool:
    """Indica se è attiva la modalità PostgreSQL tramite DATABASE_URL."""
    if database_url is not None:
        return normalize_database_url(database_url) is not None
    return get_database_url() is not None


def get_db_path() -> Path:
    """Restituisce il percorso del database SQLite locale."""
    env_path = os.getenv("BIVACCHI_DB_PATH")
    return Path(env_path) if env_path else DEFAULT_DB_PATH


def get_integrity_error_types() -> tuple[type[BaseException], ...]:
    """Restituisce le eccezioni di vincolo di integrità per SQLite e PostgreSQL."""
    errors: list[type[BaseException]] = [sqlite3.IntegrityError]
    try:
        import psycopg

        errors.append(psycopg.IntegrityError)
    except ImportError:
        pass
    return tuple(errors)


def get_db_error_types() -> tuple[type[BaseException], ...]:
    """Restituisce le eccezioni di errore connessione/database supportate."""
    errors: list[type[BaseException]] = [sqlite3.Error]
    try:
        import psycopg

        errors.append(psycopg.Error)
    except ImportError:
        pass
    return tuple(errors)


class DatabaseConnection:
    """Wrapper uniforme per connessioni SQLite e psycopg v3."""

    def __init__(self, conn: Any, *, is_postgres: bool) -> None:
        self._conn = conn
        self.is_postgres = is_postgres
        self._closed = False

    @property
    def integrity_error_types(self) -> tuple[type[BaseException], ...]:
        """Eccezioni sollevate in caso di violazione di chiavi/vincoli."""
        return get_integrity_error_types()

    def adapt_sql(self, sql: str) -> str:
        """Adatta i placeholder SQLite ('?') a quelli psycopg ('%s') su PostgreSQL."""
        if self.is_postgres:
            return sql.replace("?", "%s")
        return sql

    def execute(
        self,
        sql: str,
        params: Sequence[Any] | tuple[Any, ...] = (),
    ) -> Any:
        """Esegue una query parametrica adattando i placeholder al backend attivo."""
        return self._conn.execute(self.adapt_sql(sql), params)

    def executemany(
        self,
        sql: str,
        seq_of_params: Sequence[Sequence[Any]],
    ) -> Any:
        """Esegue una query batch compatibile sia con sqlite3 sia con psycopg v3."""
        adapted = self.adapt_sql(sql)
        if not self.is_postgres:
            return self._conn.executemany(adapted, seq_of_params)

        if hasattr(self._conn, "cursor"):
            with self._conn.cursor() as cur:
                return cur.executemany(adapted, seq_of_params)
        return self._conn.executemany(adapted, seq_of_params)

    def commit(self) -> None:
        """Conferma la transazione corrente."""
        self._conn.commit()

    def rollback(self) -> None:
        """Annulla la transazione corrente."""
        self._conn.rollback()

    def close(self) -> None:
        """Chiude la connessione in modo idempotente."""
        if not self._closed:
            self._conn.close()
            self._closed = True

    def __enter__(self) -> DatabaseConnection:
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        try:
            if exc_type is not None:
                self.rollback()
            else:
                self.commit()
        finally:
            self.close()


def open_db_connection(
    *,
    db_path: Optional[Path] = None,
    database_url: Optional[str] = None,
    require_existing_sqlite: bool = False,
) -> DatabaseConnection:
    """Apre una connessione PostgreSQL (se database_url è valorizzata) o SQLite."""
    normalized_url = normalize_database_url(database_url)
    if normalized_url is not None:
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise RuntimeError(
                "Il pacchetto 'psycopg' è richiesto quando DATABASE_URL è impostata."
            ) from exc

        conn = psycopg.connect(
            normalized_url,
            connect_timeout=10,
            row_factory=dict_row,
        )
        return DatabaseConnection(conn, is_postgres=True)

    target_path = db_path if db_path is not None else get_db_path()
    if require_existing_sqlite and not target_path.is_file():
        raise FileNotFoundError(f"Database non disponibile: {target_path}")
    if not require_existing_sqlite:
        target_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(target_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return DatabaseConnection(conn, is_postgres=False)


def ensure_bivacchi_table(db: DatabaseConnection) -> None:
    """Crea la tabella bivacchi se non esiste ancora nel database."""
    ddl = POSTGRES_CREATE_TABLE_SQL if db.is_postgres else SQLITE_CREATE_TABLE_SQL
    db.execute(ddl)


def build_insert_sql(*, is_postgres: bool) -> str:
    """Restituisce la query INSERT parametrica per SQLite o PostgreSQL."""
    if is_postgres:
        placeholders = ", ".join(["%s"] * (len(BIVACCHI_COLUMNS) - 1) + ["%s::jsonb"])
    else:
        placeholders = ", ".join(["?"] * len(BIVACCHI_COLUMNS))
    columns = ", ".join(BIVACCHI_COLUMNS)
    return f"INSERT INTO bivacchi ({columns}) VALUES ({placeholders})"


def build_upsert_sql(*, is_postgres: bool, skip_existing: bool = False) -> str:
    """Restituisce la query INSERT ... ON CONFLICT per SQLite o PostgreSQL."""
    base_insert = build_insert_sql(is_postgres=is_postgres)
    if skip_existing:
        return f"{base_insert} ON CONFLICT (id) DO NOTHING"

    assignments = ",\n    ".join(
        f"{col} = EXCLUDED.{col}" for col in BIVACCHI_COLUMNS if col != "id"
    )
    return f"{base_insert}\nON CONFLICT (id) DO UPDATE SET\n    {assignments}"


def build_update_sql(*, is_postgres: bool) -> str:
    """Restituisce la query UPDATE parametrica per SQLite o PostgreSQL."""
    placeholder = "%s" if is_postgres else "?"
    assignments = []
    for col in BIVACCHI_COLUMNS:
        if col == "id":
            continue
        if col == "fonti_url" and is_postgres:
            assignments.append(f"{col} = %s::jsonb")
        else:
            assignments.append(f"{col} = {placeholder}")
    set_clause = ",\n    ".join(assignments)
    return f"UPDATE bivacchi SET\n    {set_clause}\nWHERE id = {placeholder}"


def serialize_bivacco_row(
    bivacco: Bivacco,
    *,
    is_postgres: bool = False,
) -> tuple[Any, ...]:
    """Serializza un Bivacco nei tipi colonna previsti dal backend DB."""
    if is_postgres:
        acqua_val: Optional[bool | int] = bivacco.acqua_vicina
    else:
        acqua_val = (
            None if bivacco.acqua_vicina is None else int(bivacco.acqua_vicina)
        )

    stato_val = (
        bivacco.stato.value
        if hasattr(bivacco.stato, "value")
        else str(bivacco.stato)
    )
    fonti_json = json.dumps(
        [str(url) for url in bivacco.fonti_url],
        ensure_ascii=False,
    )
    return (
        bivacco.id,
        bivacco.nome,
        bivacco.gruppo_montuoso,
        bivacco.comune,
        bivacco.provincia,
        bivacco.quota_m,
        bivacco.posti_letto,
        bivacco.lat,
        bivacco.lon,
        acqua_val,
        stato_val,
        bivacco.note_accesso,
        fonti_json,
    )


def row_to_bivacco(row: Mapping[str, Any] | sqlite3.Row) -> Bivacco:
    """Converte una riga SQLite o PostgreSQL in un'istanza validata di Bivacco."""
    fonti_raw = row["fonti_url"]
    if isinstance(fonti_raw, str):
        fonti_url = json.loads(fonti_raw) if fonti_raw else []
    elif fonti_raw is None:
        fonti_url = []
    else:
        fonti_url = list(fonti_raw)

    acqua_raw = row["acqua_vicina"]
    acqua_vicina = None if acqua_raw is None else bool(acqua_raw)

    return Bivacco(
        id=row["id"],
        nome=row["nome"],
        gruppo_montuoso=row["gruppo_montuoso"],
        comune=row["comune"],
        provincia=row["provincia"],
        quota_m=row["quota_m"],
        posti_letto=row["posti_letto"],
        lat=row["lat"],
        lon=row["lon"],
        acqua_vicina=acqua_vicina,
        stato=row["stato"],
        note_accesso=row["note_accesso"],
        fonti_url=fonti_url,
    )
