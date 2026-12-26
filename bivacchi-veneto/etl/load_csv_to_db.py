"""Script ETL per importare data/raw/bivacchi_manuali.csv in SQLite o PostgreSQL."""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from pydantic import ValidationError

# Assicura che la root del progetto sia nel sys.path anche se eseguito direttamente
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.db import (
    BIVACCHI_COLUMNS,
    DEFAULT_DB_PATH,
    build_upsert_sql,
    ensure_bivacchi_table,
    get_database_url,
    normalize_database_url,
    open_db_connection,
    serialize_bivacco_row,
)
from backend.models import Bivacco, StatoBivacco

DB_PATH = DEFAULT_DB_PATH
CSV_PATH = PROJECT_ROOT / "data" / "raw" / "bivacchi_manuali.csv"

EXPECTED_COLUMNS = BIVACCHI_COLUMNS

REQUIRED_COLUMNS = (
    "id",
    "nome",
    "gruppo_montuoso",
    "comune",
    "provincia",
    "quota_m",
    "lat",
    "lon",
)

_BOOL_TRUE = frozenset({"true", "1", "si", "sì", "yes", "y", "t", "vero"})
_BOOL_FALSE = frozenset({"false", "0", "no", "n", "f", "falso"})


@dataclass(frozen=True)
class DiscardedRow:
    """Rappresenta una riga del CSV scartata durante la validazione."""

    line_number: int
    row_id: Optional[str]
    reason: str


@dataclass(frozen=True)
class LoadSummary:
    """Riepilogo dell'esecuzione ETL CSV -> Database."""

    rows_read: int
    inserted: int
    updated: int
    discarded: list[DiscardedRow]
    total_in_db: int
    skipped: int = 0


def _clean_str(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    stripped = value.strip()
    return stripped if stripped else None


def _parse_required_str(value: Optional[str], field_name: str) -> str:
    cleaned = _clean_str(value)
    if cleaned is None:
        raise ValueError(f"Campo obbligatorio '{field_name}' mancante o vuoto")
    return cleaned


def _parse_int(
    value: Optional[str],
    field_name: str,
    required: bool = False,
) -> Optional[int]:
    cleaned = _clean_str(value)
    if cleaned is None:
        if required:
            raise ValueError(f"Campo obbligatorio '{field_name}' mancante o vuoto")
        return None
    try:
        return int(cleaned)
    except ValueError as exc:
        raise ValueError(
            f"Valore intero non valido per '{field_name}': '{cleaned}'"
        ) from exc


def _parse_float(
    value: Optional[str],
    field_name: str,
    required: bool = False,
) -> Optional[float]:
    cleaned = _clean_str(value)
    if cleaned is None:
        if required:
            raise ValueError(f"Campo obbligatorio '{field_name}' mancante o vuoto")
        return None
    try:
        parsed = float(cleaned.replace(",", "."))
    except ValueError as exc:
        raise ValueError(
            f"Valore numerico non valido per '{field_name}': '{cleaned}'"
        ) from exc
    if not math.isfinite(parsed):
        raise ValueError(f"Valore non finito per '{field_name}': '{cleaned}'")
    return parsed


def _parse_bool(value: Optional[str], field_name: str) -> Optional[bool]:
    cleaned = _clean_str(value)
    if cleaned is None:
        return None
    lowered = cleaned.lower()
    if lowered in _BOOL_TRUE:
        return True
    if lowered in _BOOL_FALSE:
        return False
    raise ValueError(
        f"Valore booleano non valido per '{field_name}': '{cleaned}' "
        "(attesi true/false, 1/0, si/no)"
    )


def _parse_stato(value: Optional[str]) -> str:
    cleaned = _clean_str(value)
    if cleaned is None:
        return StatoBivacco.APERTO.value
    return cleaned.lower()


def _parse_fonti_url(value: Optional[str]) -> list[str]:
    cleaned = _clean_str(value)
    if cleaned is None:
        return []
    if cleaned.startswith("["):
        try:
            decoded = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Formato JSON non valido per 'fonti_url': {exc.msg}"
            ) from exc
        if not isinstance(decoded, list) or not all(isinstance(u, str) for u in decoded):
            raise ValueError(
                "Il campo JSON 'fonti_url' deve essere una lista di stringhe"
            )
        return [u.strip() for u in decoded if u.strip()]

    return [part.strip() for part in re.split(r"[;|]+", cleaned) if part.strip()]


def _format_validation_error(exc: ValidationError) -> str:
    parts: list[str] = []
    for err in exc.errors():
        loc = ".".join(str(item) for item in err.get("loc", ()))
        msg = err.get("msg", "errore di validazione")
        parts.append(f"{loc}: {msg}" if loc else msg)
    return "; ".join(parts)


def parse_csv_row(row: dict[Optional[str], Optional[str]]) -> Bivacco:
    """Converte e valida una riga del CSV rispetto al modello Pydantic Bivacco."""
    if None in row:
        raise ValueError(
            "Numero di colonne superiore all'intestazione CSV (verificare eventuali virgole non quotate)"
        )

    payload: dict[str, Any] = {
        "id": _parse_required_str(row.get("id"), "id"),
        "nome": _parse_required_str(row.get("nome"), "nome"),
        "gruppo_montuoso": _parse_required_str(
            row.get("gruppo_montuoso"), "gruppo_montuoso"
        ),
        "comune": _parse_required_str(row.get("comune"), "comune"),
        "provincia": _parse_required_str(row.get("provincia"), "provincia"),
        "quota_m": _parse_int(row.get("quota_m"), "quota_m", required=True),
        "posti_letto": _parse_int(row.get("posti_letto"), "posti_letto", required=False),
        "lat": _parse_float(row.get("lat"), "lat", required=True),
        "lon": _parse_float(row.get("lon"), "lon", required=True),
        "acqua_vicina": _parse_bool(row.get("acqua_vicina"), "acqua_vicina"),
        "stato": _parse_stato(row.get("stato")),
        "note_accesso": _clean_str(row.get("note_accesso")),
        "fonti_url": _parse_fonti_url(row.get("fonti_url")),
    }
    return Bivacco.model_validate(payload)


def _is_blank_row(row: dict[Optional[str], Optional[str]]) -> bool:
    for key, value in row.items():
        if key is None and value:
            return False
        if _clean_str(value) is not None:
            return False
    return True


def _resolve_target_database(
    db_path: Optional[Path],
    database_url: Optional[str],
) -> tuple[Optional[Path], Optional[str]]:
    """Risolve il target SQLite o PostgreSQL dando priorità a db_path esplicito."""
    if database_url is not None:
        normalized = normalize_database_url(database_url)
        if normalized is not None:
            return None, normalized
    if db_path is not None:
        return db_path, None

    env_url = get_database_url()
    if env_url is not None:
        return None, env_url
    return DB_PATH, None


def load_csv_to_db(
    csv_path: Path = CSV_PATH,
    db_path: Optional[Path] = None,
    *,
    database_url: Optional[str] = None,
    skip_existing: bool = False,
) -> LoadSummary:
    """Legge il CSV manuale, valida le righe ed esegue upsert in SQLite o PostgreSQL."""
    if not csv_path.is_file():
        raise FileNotFoundError(f"File CSV non trovato: {csv_path}")

    rows_read = 0
    valid_bivacchi: list[Bivacco] = []
    discarded: list[DiscardedRow] = []

    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise ValueError(f"File CSV vuoto o privo di intestazione: {csv_path}")

        fieldnames = [name.strip() for name in reader.fieldnames if name is not None]
        reader.fieldnames = fieldnames
        missing_required = [col for col in REQUIRED_COLUMNS if col not in fieldnames]
        if missing_required:
            raise ValueError(
                f"Intestazione CSV priva di colonne obbligatorie: {', '.join(missing_required)}"
            )

        for line_number, raw_row in enumerate(reader, start=2):
            if _is_blank_row(raw_row):
                continue

            rows_read += 1
            try:
                bivacco = parse_csv_row(raw_row)
            except ValidationError as exc:
                discarded.append(
                    DiscardedRow(
                        line_number=line_number,
                        row_id=_clean_str(raw_row.get("id")),
                        reason=_format_validation_error(exc),
                    )
                )
                continue
            except ValueError as exc:
                discarded.append(
                    DiscardedRow(
                        line_number=line_number,
                        row_id=_clean_str(raw_row.get("id")),
                        reason=str(exc),
                    )
                )
                continue

            valid_bivacchi.append(bivacco)

    target_db_path, target_database_url = _resolve_target_database(
        db_path=db_path,
        database_url=database_url,
    )

    inserted = 0
    updated = 0
    skipped = 0

    with open_db_connection(
        db_path=target_db_path,
        database_url=target_database_url,
        require_existing_sqlite=False,
    ) as db:
        ensure_bivacchi_table(db)
        existing_ids = {
            row["id"] for row in db.execute("SELECT id FROM bivacchi").fetchall()
        }

        serialized_rows: list[tuple[Any, ...]] = []
        for bivacco in valid_bivacchi:
            if bivacco.id in existing_ids:
                if skip_existing:
                    skipped += 1
                else:
                    updated += 1
            else:
                inserted += 1
                existing_ids.add(bivacco.id)
            serialized_rows.append(
                serialize_bivacco_row(bivacco, is_postgres=db.is_postgres)
            )

        if serialized_rows:
            upsert_sql = build_upsert_sql(
                is_postgres=db.is_postgres,
                skip_existing=skip_existing,
            )
            db.executemany(upsert_sql, serialized_rows)

        total_row = db.execute("SELECT COUNT(*) AS total FROM bivacchi").fetchone()
        total_in_db = int(total_row["total"])

    return LoadSummary(
        rows_read=rows_read,
        inserted=inserted,
        updated=updated,
        discarded=discarded,
        total_in_db=total_in_db,
        skipped=skipped,
    )


def _print_summary(summary: LoadSummary, csv_path: Path, target_label: str) -> None:
    print(f"Importazione CSV -> DB completata ({csv_path} -> {target_label})")
    print(f"- Righe lette   : {summary.rows_read}")
    print(f"- Nuovi inseriti: {summary.inserted}")
    print(f"- Aggiornati    : {summary.updated}")
    if summary.skipped:
        print(f"- Saltati       : {summary.skipped}")
    print(f"- Scartate      : {len(summary.discarded)}")
    print(f"- Totale nel DB : {summary.total_in_db}")
    if summary.discarded:
        print("Dettaglio righe scartate:")
        for item in summary.discarded:
            row_label = item.row_id if item.row_id else "N/D"
            print(f"  * Riga {item.line_number} (id={row_label}): {item.reason}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Carica i bivacchi da data/raw/bivacchi_manuali.csv in SQLite o PostgreSQL."
    )
    parser.add_argument(
        "--csv-path",
        type=Path,
        default=CSV_PATH,
        help="Percorso al file CSV sorgente.",
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=None,
        help="Percorso al database SQLite di destinazione (forza SQLite ignorando DATABASE_URL).",
    )
    parser.add_argument(
        "--database-url",
        type=str,
        default=None,
        help="URL PostgreSQL di destinazione (alternativa alla variabile DATABASE_URL).",
    )
    parser.add_argument(
        "--skip-existing",
        action="store_true",
        help="Non sovrascrive i record già presenti nel DB (ON CONFLICT (id) DO NOTHING).",
    )
    args = parser.parse_args()

    summary = load_csv_to_db(
        csv_path=args.csv_path,
        db_path=args.db_path,
        database_url=args.database_url,
        skip_existing=args.skip_existing,
    )
    target_db_path, target_database_url = _resolve_target_database(
        db_path=args.db_path,
        database_url=args.database_url,
    )
    target_label = "PostgreSQL (DATABASE_URL)" if target_database_url else str(target_db_path)
    _print_summary(summary, csv_path=args.csv_path, target_label=target_label)


if __name__ == "__main__":
    main()
