"""Script ETL per validare data/raw/osm.json e popolare data/processed/bivacchi.db."""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
from pathlib import Path
from typing import Optional

# Assicura che la root del progetto sia nel sys.path anche se eseguito direttamente
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.models import Bivacco
from etl.seed_mock_db import (
    CREATE_TABLE_SQL,
    DB_PATH,
    UPSERT_BIVACCO_SQL,
    _serialize_row,
)

RAW_OSM_PATH = PROJECT_ROOT / "data" / "raw" / "osm.json"
BACKUP_DB_PATH = PROJECT_ROOT / "data" / "processed" / "bivacchi.mock.bak.db"


def load_validated_bivacchi(raw_path: Path = RAW_OSM_PATH) -> list[Bivacco]:
    """Carica e valida i record JSON grezzi rispetto allo schema Pydantic Bivacco."""
    if not raw_path.is_file():
        raise FileNotFoundError(f"File dati grezzi non trovato: {raw_path}")

    payload = json.loads(raw_path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError(f"Il file {raw_path} deve contenere una lista JSON.")

    return [Bivacco.model_validate(item) for item in payload]


def backup_database(
    db_path: Path = DB_PATH,
    backup_path: Path = BACKUP_DB_PATH,
) -> Optional[Path]:
    """Crea una copia di backup del DB esistente se il backup non esiste ancora."""
    if db_path.is_file() and not backup_path.exists():
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(db_path, backup_path)
        return backup_path
    return None


def populate_database(
    raw_path: Path = RAW_OSM_PATH,
    db_path: Path = DB_PATH,
    backup_path: Path = BACKUP_DB_PATH,
    replace_existing: bool = True,
) -> dict[str, int]:
    """Valida i bivacchi dal JSON grezzo e li carica in SQLite con upsert."""
    bivacchi = load_validated_bivacchi(raw_path)
    backup_database(db_path=db_path, backup_path=backup_path)

    db_path.parent.mkdir(parents=True, exist_ok=True)
    rows = [_serialize_row(b) for b in bivacchi]

    with sqlite3.connect(db_path) as conn:
        conn.execute(CREATE_TABLE_SQL)
        if replace_existing:
            conn.execute("DELETE FROM bivacchi")
        conn.executemany(UPSERT_BIVACCO_SQL, rows)
        conn.commit()

        total = conn.execute("SELECT COUNT(*) FROM bivacchi").fetchone()[0]
        nd_prov = conn.execute(
            "SELECT COUNT(*) FROM bivacchi WHERE provincia = 'ND'"
        ).fetchone()[0]
        missing_comune = conn.execute(
            "SELECT COUNT(*) FROM bivacchi WHERE comune = 'Non specificato'"
        ).fetchone()[0]

    return {
        "loaded": len(bivacchi),
        "total_in_db": total,
        "provincia_nd": nd_prov,
        "comune_non_specificato": missing_comune,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Carica i bivacchi validati da data/raw/osm.json in bivacchi.db."
    )
    parser.add_argument(
        "--raw-path",
        type=Path,
        default=RAW_OSM_PATH,
        help="Percorso al file JSON normalizzato sorgente.",
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=DB_PATH,
        help="Percorso al database SQLite di destinazione.",
    )
    parser.add_argument(
        "--append",
        action="store_true",
        help="Esegue upsert senza svuotare prima i record esistenti.",
    )
    args = parser.parse_args()

    stats = populate_database(
        raw_path=args.raw_path,
        db_path=args.db_path,
        replace_existing=not args.append,
    )
    print(
        f"Database aggiornato in {args.db_path}: "
        f"{stats['total_in_db']} bivacchi totali "
        f"(caricati {stats['loaded']}, provincia='ND': {stats['provincia_nd']}, "
        f"comune='Non specificato': {stats['comune_non_specificato']})."
    )


if __name__ == "__main__":
    main()
