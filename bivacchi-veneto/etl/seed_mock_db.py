"""Script per generare il database SQLite di test con 5 bivacchi reali del Veneto."""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

# Assicura che la root del progetto sia nel sys.path anche se eseguito direttamente
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.models import Bivacco, StatoBivacco

DB_PATH = PROJECT_ROOT / "data" / "processed" / "bivacchi.db"

CREATE_TABLE_SQL = """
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

UPSERT_BIVACCO_SQL = """
INSERT INTO bivacchi (
    id, nome, gruppo_montuoso, comune, provincia, quota_m,
    posti_letto, lat, lon, acqua_vicina, stato, note_accesso, fonti_url
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(id) DO UPDATE SET
    nome = excluded.nome,
    gruppo_montuoso = excluded.gruppo_montuoso,
    comune = excluded.comune,
    provincia = excluded.provincia,
    quota_m = excluded.quota_m,
    posti_letto = excluded.posti_letto,
    lat = excluded.lat,
    lon = excluded.lon,
    acqua_vicina = excluded.acqua_vicina,
    stato = excluded.stato,
    note_accesso = excluded.note_accesso,
    fonti_url = excluded.fonti_url;
"""


def get_mock_bivacchi() -> list[Bivacco]:
    """Restituisce 5 bivacchi reali del Veneto validati tramite Pydantic."""
    raw_records = [
        {
            "id": "bivacco-fanton",
            "nome": "Bivacco Fratelli Fanton",
            "gruppo_montuoso": "Marmarole",
            "comune": "Auronzo di Cadore",
            "provincia": "BL",
            "quota_m": 2667,
            "posti_letto": 12,
            "lat": 46.50573,
            "lon": 12.34286,
            "acqua_vicina": False,
            "stato": StatoBivacco.APERTO,
            "note_accesso": (
                "Da Auronzo di Cadore / Val d'Oten passando per il Rifugio Chiggiato "
                "e Forcella Marmarole (sentieri CAI 260 e 280, difficoltà EE/EEA)."
            ),
            "fonti_url": ["https://www.cai.it/"],
        },
        {
            "id": "bivacco-dal-bianco",
            "nome": "Bivacco Marco Dal Bianco",
            "gruppo_montuoso": "Marmolada",
            "comune": "Rocca Pietore",
            "provincia": "BL",
            "quota_m": 2727,
            "posti_letto": 9,
            "lat": 46.42917,
            "lon": 11.84541,
            "acqua_vicina": False,
            "stato": StatoBivacco.APERTO,
            "note_accesso": (
                "Da Malga Ciapela attraverso la Val Ombretta e il Rifugio Falier "
                "fino al Passo Ombretta (sentiero CAI 610, difficoltà EE)."
            ),
            "fonti_url": [
                "https://www.planetmountain.com/",
                "https://www.escursionismo.it/",
            ],
        },
        {
            "id": "bivacco-bedin",
            "nome": "Bivacco Margherita Bedin",
            "gruppo_montuoso": "Pale di San Lucano",
            "comune": "Taibon Agordino",
            "provincia": "BL",
            "quota_m": 2210,
            "posti_letto": 9,
            "lat": 46.31334,
            "lon": 11.97886,
            "acqua_vicina": False,
            "stato": StatoBivacco.APERTO,
            "note_accesso": (
                "Da Pradimezzo (Cencenighe Agordino) salendo verso la Val di San Lucano "
                "e le Pale (sentiero CAI 764, difficoltà EE)."
            ),
            "fonti_url": ["https://www.cai.it/"],
        },
        {
            "id": "bivacco-biasin",
            "nome": "Bivacco Giancarlo Biasin",
            "gruppo_montuoso": "Pale di San Martino - Monte Agner",
            "comune": "Voltago Agordino",
            "provincia": "BL",
            "quota_m": 2650,
            "posti_letto": 9,
            "lat": 46.27562,
            "lon": 11.95163,
            "acqua_vicina": False,
            "stato": StatoBivacco.APERTO,
            "note_accesso": (
                "Da Frassenè Agordino per il Rifugio Scarpa-Gurekian e la Ferrata "
                "Stella Alpina o via normale dell'Agner verso Forcella Pizzon (EEA)."
            ),
            "fonti_url": ["https://www.planetmountain.com/"],
        },
        {
            "id": "bivacco-slataper",
            "nome": "Bivacco Giuliano e Scipio Slataper",
            "gruppo_montuoso": "Sorapiss",
            "comune": "San Vito di Cadore",
            "provincia": "BL",
            "quota_m": 2650,
            "posti_letto": 3,
            "lat": 46.50001,
            "lon": 12.21550,
            "acqua_vicina": False,
            "stato": StatoBivacco.APERTO,
            "note_accesso": (
                "Da San Vito di Cadore per il Rifugio San Marco e Forcella Grande "
                "(sentieri CAI 226 e 246, difficoltà EE)."
            ),
            "fonti_url": [
                "https://www.cai.it/",
                "https://www.escursionismo.it/",
            ],
        },
    ]
    return [Bivacco(**record) for record in raw_records]


def _serialize_row(bivacco: Bivacco) -> tuple:
    acqua_val = None if bivacco.acqua_vicina is None else int(bivacco.acqua_vicina)
    fonti_json = json.dumps([str(url) for url in bivacco.fonti_url], ensure_ascii=False)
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
        str(bivacco.stato),
        bivacco.note_accesso,
        fonti_json,
    )


def seed_database(db_path: Path = DB_PATH) -> int:
    """Crea il database SQLite e inserisce i bivacchi mock validati."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    bivacchi = get_mock_bivacchi()

    with sqlite3.connect(db_path) as conn:
        conn.execute(CREATE_TABLE_SQL)
        conn.executemany(UPSERT_BIVACCO_SQL, [_serialize_row(b) for b in bivacchi])
        conn.commit()
        count = conn.execute("SELECT COUNT(*) FROM bivacchi").fetchone()[0]

    return count


def main() -> None:
    count = seed_database(DB_PATH)
    print(f"Database generato in {DB_PATH} con {count} bivacchi.")


if __name__ == "__main__":
    main()
