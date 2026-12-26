"""Test per l'importazione CSV -> SQLite tramite etl/load_csv_to_db.py."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import app, get_db_path
from etl.load_csv_to_db import load_csv_to_db


def test_load_csv_to_db_inserts_updates_nulls_and_discarded(tmp_path: Path) -> None:
    csv_path = tmp_path / "bivacchi.csv"
    db_path = tmp_path / "bivacchi.db"

    csv_content = (
        "id,nome,gruppo_montuoso,comune,provincia,quota_m,posti_letto,lat,lon,acqua_vicina,stato,note_accesso,fonti_url\n"
        "bivacco-alpha,Bivacco Alpha,Dolomiti Bellunesi,Frassenè Agordino,bl,2100,,46.25,11.95,,,,\n"
        "bivacco-beta,Bivacco Beta,Marmarole,Auronzo di Cadore,BL,2600,8,46.50,12.34,si,chiuso,Sentiero CAI 260; difficoltà EE,https://www.cai.it/;https://www.example.org/\n"
        "RIGA_INVALIDA,Bivacco Errato,Gruppo,Comune,BL,abc,4,46.1,12.1,no,aperto,,\n"
        "bivacco-bad-url,Bivacco Bad URL,Gruppo,Comune,BL,2000,4,46.1,12.1,false,aperto,,not-a-url\n"
    )
    csv_path.write_text(csv_content, encoding="utf-8")

    first = load_csv_to_db(csv_path=csv_path, db_path=db_path)
    assert first.rows_read == 4
    assert first.inserted == 2
    assert first.updated == 0
    assert len(first.discarded) == 2
    assert first.discarded[0].line_number == 4
    assert "quota_m" in first.discarded[0].reason
    assert first.discarded[1].line_number == 5
    assert "fonti_url" in first.discarded[1].reason
    assert first.total_in_db == 2

    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        alpha = conn.execute(
            "SELECT * FROM bivacchi WHERE id = 'bivacco-alpha'"
        ).fetchone()
        assert alpha is not None
        assert alpha["provincia"] == "BL"
        assert alpha["comune"] == "Frassenè Agordino"
        assert alpha["posti_letto"] is None
        assert alpha["acqua_vicina"] is None
        assert alpha["stato"] == "aperto"
        assert alpha["note_accesso"] is None
        assert alpha["fonti_url"] == "[]"

        beta = conn.execute(
            "SELECT * FROM bivacchi WHERE id = 'bivacco-beta'"
        ).fetchone()
        assert beta is not None
        assert beta["acqua_vicina"] == 1
        assert beta["stato"] == "chiuso"

    # Riesecuzione idempotente + aggiornamento di una riga esistente
    updated_csv = csv_content.replace("2100,,46.25", "2150,6,46.25")
    csv_path.write_text(updated_csv, encoding="utf-8")

    second = load_csv_to_db(csv_path=csv_path, db_path=db_path)
    assert second.rows_read == 4
    assert second.inserted == 0
    assert second.updated == 2
    assert len(second.discarded) == 2
    assert second.total_in_db == 2

    # Verifica coerenza con FastAPI + Pydantic
    app.dependency_overrides[get_db_path] = lambda: db_path
    try:
        with TestClient(app) as client:
            resp = client.get("/bivacchi")
            assert resp.status_code == 200
            items = resp.json()
            assert len(items) == 2
            alpha_api = client.get("/bivacchi/bivacco-alpha").json()
            assert alpha_api["quota_m"] == 2150
            assert alpha_api["posti_letto"] == 6
            assert alpha_api["acqua_vicina"] is None
    finally:
        app.dependency_overrides.clear()
