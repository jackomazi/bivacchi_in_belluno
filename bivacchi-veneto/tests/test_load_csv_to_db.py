"""Test per l'importazione CSV -> SQLite tramite etl/load_csv_to_db.py."""

from __future__ import annotations

import sqlite3
import sys
import types
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.db import get_database_url
from backend.main import app, get_db_path
from etl.load_csv_to_db import load_csv_to_db, main as load_csv_main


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
    app.dependency_overrides[get_database_url] = lambda: None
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


def test_load_csv_to_db_skip_existing_preserves_modified_rows(tmp_path: Path) -> None:
    csv_path = tmp_path / "bivacchi.csv"
    db_path = tmp_path / "bivacchi.db"

    csv_path.write_text(
        "id,nome,gruppo_montuoso,comune,provincia,quota_m,posti_letto,lat,lon,acqua_vicina,stato,note_accesso,fonti_url\n"
        "bivacco-alpha,Bivacco Alpha,Dolomiti Bellunesi,Belluno,BL,2100,6,46.25,12.15,si,aperto,Nota iniziale,https://www.cai.it/\n",
        encoding="utf-8",
    )
    first = load_csv_to_db(csv_path=csv_path, db_path=db_path)
    assert first.inserted == 1
    assert first.skipped == 0

    # Simula modifica fatta da API sul DB, poi CSV aggiornato con nuova riga + vecchia riga cambiata
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "UPDATE bivacchi SET nome = 'Bivacco Alpha Modificato In Prod' WHERE id = 'bivacco-alpha'"
        )
        conn.commit()

    csv_path.write_text(
        "id,nome,gruppo_montuoso,comune,provincia,quota_m,posti_letto,lat,lon,acqua_vicina,stato,note_accesso,fonti_url\n"
        "bivacco-alpha,Bivacco Alpha Dal CSV,Dolomiti Bellunesi,Belluno,BL,2100,6,46.25,12.15,si,aperto,Nota CSV,https://www.cai.it/\n"
        "bivacco-gamma,Bivacco Gamma,Lagorai,Castello Tesino,TN,2250,8,46.15,11.62,no,aperto,,https://www.cai.it/\n",
        encoding="utf-8",
    )

    second = load_csv_to_db(csv_path=csv_path, db_path=db_path, skip_existing=True)
    assert second.rows_read == 2
    assert second.inserted == 1
    assert second.updated == 0
    assert second.skipped == 1
    assert second.total_in_db == 2

    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        alpha = conn.execute(
            "SELECT nome FROM bivacchi WHERE id = 'bivacco-alpha'"
        ).fetchone()
        gamma = conn.execute(
            "SELECT provincia FROM bivacchi WHERE id = 'bivacco-gamma'"
        ).fetchone()
        assert alpha["nome"] == "Bivacco Alpha Modificato In Prod"
        assert gamma["provincia"] == "TN"


def test_load_csv_to_db_postgres_mode_and_cli_skip_existing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    csv_path = tmp_path / "bivacchi.csv"
    csv_path.write_text(
        "id,nome,gruppo_montuoso,comune,provincia,quota_m,posti_letto,lat,lon,acqua_vicina,stato,note_accesso,fonti_url\n"
        "bivacco-alpha,Bivacco Alpha,Dolomiti,Belluno,BL,2100,6,46.25,12.15,si,aperto,Nota,https://www.cai.it/\n"
        "bivacco-beta,Bivacco Beta,Lagorai,Trento,TN,2200,8,46.10,11.50,no,aperto,,\n",
        encoding="utf-8",
    )

    executed_ddls: list[str] = []
    executed_batch_sql: list[str] = []
    store: dict[str, dict] = {
        "bivacco-alpha": {"id": "bivacco-alpha", "nome": "Già Su Supabase"}
    }

    class FakePgCursor:
        def __init__(self, rows=None) -> None:
            self._rows = rows or []

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_val, exc_tb) -> None:
            pass

        def fetchall(self):
            return list(self._rows)

        def fetchone(self):
            return self._rows[0] if self._rows else None

        def executemany(self, sql: str, seq):
            executed_batch_sql.append(sql)
            do_nothing = "ON CONFLICT (id) DO NOTHING" in sql
            for row in seq:
                row_id = row[0]
                if row_id in store and do_nothing:
                    continue
                store[row_id] = {"id": row_id, "nome": row[1]}

    class FakePgConn:
        def cursor(self):
            return FakePgCursor()

        def execute(self, sql: str, params=()):
            if sql.strip().startswith("CREATE TABLE"):
                executed_ddls.append(sql)
                return FakePgCursor()
            if "SELECT id FROM bivacchi" in sql:
                return FakePgCursor([{"id": k} for k in store])
            if "COUNT(*)" in sql:
                return FakePgCursor([{"total": len(store)}])
            return FakePgCursor()

        def commit(self) -> None:
            pass

        def rollback(self) -> None:
            pass

        def close(self) -> None:
            pass

    fake_psycopg = types.ModuleType("psycopg")
    fake_psycopg.connect = lambda dsn, **kwargs: FakePgConn()
    fake_psycopg.Error = Exception
    fake_psycopg.IntegrityError = Exception
    fake_rows = types.ModuleType("psycopg.rows")
    fake_rows.dict_row = object()
    fake_psycopg.rows = fake_rows

    monkeypatch.setitem(sys.modules, "psycopg", fake_psycopg)
    monkeypatch.setitem(sys.modules, "psycopg.rows", fake_rows)
    monkeypatch.setenv("DATABASE_URL", "postgres://user:pass@localhost:5432/postgres")
    monkeypatch.setattr(
        sys,
        "argv",
        ["etl.load_csv_to_db", "--csv-path", str(csv_path), "--skip-existing"],
    )

    load_csv_main()

    assert executed_ddls
    assert "acqua_vicina BOOLEAN" in executed_ddls[0]
    assert "fonti_url JSONB" in executed_ddls[0]
    assert executed_batch_sql
    assert "ON CONFLICT (id) DO NOTHING" in executed_batch_sql[0]
    assert "%s::jsonb" in executed_batch_sql[0]
    assert store["bivacco-alpha"]["nome"] == "Già Su Supabase"
    assert store["bivacco-beta"]["nome"] == "Bivacco Beta"
