"""Script ETL per importare data/raw/bivacchi_manuali.csv in data/processed/bivacchi.db."""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from pydantic import ValidationError

# Assicura che la root del progetto sia nel sys.path anche se eseguito direttamente
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.models import Bivacco, StatoBivacco
from etl.seed_mock_db import (
    CREATE_TABLE_SQL,
    DB_PATH,
    UPSERT_BIVACCO_SQL,
    _serialize_row,
)

CSV_PATH = PROJECT_ROOT / "data" / "raw" / "bivacchi_manuali.csv"

EXPECTED_COLUMNS = (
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
    """Riepilogo dell'esecuzione ETL CSV -> SQLite."""

    rows_read: int
    inserted: int
    updated: int
    discarded: list[DiscardedRow]
    total_in_db: int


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


def load_csv_to_db(
    csv_path: Path = CSV_PATH,
    db_path: Path = DB_PATH,
) -> LoadSummary:
    """Legge il CSV manuale, valida le righe ed esegue upsert in SQLite."""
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

    db_path.parent.mkdir(parents=True, exist_ok=True)
    inserted = 0
    updated = 0

    with sqlite3.connect(db_path) as conn:
        conn.execute(CREATE_TABLE_SQL)
        existing_ids = {
            row[0] for row in conn.execute("SELECT id FROM bivacchi").fetchall()
        }

        serialized_rows: list[tuple[Any, ...]] = []
        for bivacco in valid_bivacchi:
            if bivacco.id in existing_ids:
                updated += 1
            else:
                inserted += 1
                existing_ids.add(bivacco.id)
            serialized_rows.append(_serialize_row(bivacco))

        if serialized_rows:
            conn.executemany(UPSERT_BIVACCO_SQL, serialized_rows)
        conn.commit()
        total_in_db = conn.execute("SELECT COUNT(*) FROM bivacchi").fetchone()[0]

    return LoadSummary(
        rows_read=rows_read,
        inserted=inserted,
        updated=updated,
        discarded=discarded,
        total_in_db=total_in_db,
    )


def _print_summary(summary: LoadSummary, csv_path: Path, db_path: Path) -> None:
    print(f"Importazione CSV -> SQLite completata ({csv_path} -> {db_path})")
    print(f"- Righe lette   : {summary.rows_read}")
    print(f"- Nuovi inseriti: {summary.inserted}")
    print(f"- Aggiornati    : {summary.updated}")
    print(f"- Scartate      : {len(summary.discarded)}")
    print(f"- Totale nel DB : {summary.total_in_db}")
    if summary.discarded:
        print("Dettaglio righe scartate:")
        for item in summary.discarded:
            row_label = item.row_id if item.row_id else "N/D"
            print(f"  * Riga {item.line_number} (id={row_label}): {item.reason}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Carica i bivacchi da data/raw/bivacchi_manuali.csv in bivacchi.db tramite upsert."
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
        default=DB_PATH,
        help="Percorso al database SQLite di destinazione.",
    )
    args = parser.parse_args()

    summary = load_csv_to_db(csv_path=args.csv_path, db_path=args.db_path)
    _print_summary(summary, csv_path=args.csv_path, db_path=args.db_path)


if __name__ == "__main__":
    main()
