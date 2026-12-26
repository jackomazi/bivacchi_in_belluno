"""Test per gli endpoint FastAPI di backend/main.py."""

from __future__ import annotations

import sqlite3
import sys
import types
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.db import (
    DatabaseConnection,
    get_database_url,
    normalize_database_url,
    open_db_connection,
    row_to_bivacco,
    serialize_bivacco_row,
)
from backend.main import (
    app,
    create_app,
    get_csv_path,
    get_db_connection,
    get_db_path,
    get_sync_csv_on_write,
    parse_cors_origins,
)
from backend.models import Bivacco
from etl.load_csv_to_db import load_csv_to_db
from etl.seed_mock_db import seed_database


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Client FastAPI configurato su database SQLite e CSV temporanei."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("SYNC_CSV_ON_WRITE", raising=False)
    monkeypatch.delenv("READ_ONLY_MODE", raising=False)

    db_path = tmp_path / "bivacchi.db"
    csv_path = tmp_path / "bivacchi_manuali.csv"
    seed_database(db_path)

    app.dependency_overrides[get_db_path] = lambda: db_path
    app.dependency_overrides[get_csv_path] = lambda: csv_path
    app.dependency_overrides[get_database_url] = lambda: None
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_list_bivacchi_all(client: TestClient) -> None:
    response = client.get("/bivacchi")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 5
    # Ordinati per nome
    assert [item["nome"] for item in data] == sorted(item["nome"] for item in data)


def test_list_bivacchi_filter_provincia_case_insensitive(client: TestClient) -> None:
    response = client.get("/bivacchi", params={"provincia": "bl"})
    assert response.status_code == 200
    assert len(response.json()) == 5

    response_empty = client.get("/bivacchi", params={"provincia": "VI"})
    assert response_empty.status_code == 200
    assert response_empty.json() == []


def test_list_bivacchi_filter_quota_and_posti(client: TestClient) -> None:
    response = client.get(
        "/bivacchi",
        params={"quota_min": 2650, "quota_max": 2700, "posti_letto_min": 9},
    )
    assert response.status_code == 200
    ids = {item["id"] for item in response.json()}
    assert ids == {"bivacco-fanton", "bivacco-biasin"}


def test_list_bivacchi_filter_bbox_params_and_string(client: TestClient) -> None:
    # Area attorno al Cadore/Sorapiss/Marmarole (Fanton e Slataper)
    params = {
        "min_lat": 46.48,
        "max_lat": 46.52,
        "min_lon": 12.20,
        "max_lon": 12.36,
    }
    resp_params = client.get("/bivacchi", params=params)
    assert resp_params.status_code == 200
    ids_params = {item["id"] for item in resp_params.json()}
    assert ids_params == {"bivacco-fanton", "bivacco-slataper"}

    resp_bbox = client.get(
        "/bivacchi",
        params={"bbox": "12.20,46.48,12.36,46.52"},
    )
    assert resp_bbox.status_code == 200
    ids_bbox = {item["id"] for item in resp_bbox.json()}
    assert ids_bbox == ids_params


def test_list_bivacchi_invalid_ranges(client: TestClient) -> None:
    assert client.get("/bivacchi", params={"quota_min": 3000, "quota_max": 2000}).status_code == 422
    assert client.get("/bivacchi", params={"min_lat": 47.0, "max_lat": 46.0}).status_code == 422
    assert client.get("/bivacchi", params={"bbox": "12,46,11,47"}).status_code == 422
    assert client.get("/bivacchi", params={"bbox": "invalid"}).status_code == 422
    assert client.get("/bivacchi", params={"bbox": "11,46,12,47", "min_lat": 46.0}).status_code == 422


def test_get_bivacco_by_id_found_and_not_found(client: TestClient) -> None:
    resp = client.get("/bivacchi/bivacco-fanton")
    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == "bivacco-fanton"
    assert body["quota_m"] == 2667
    assert body["posti_letto"] == 12
    assert body["fonti_url"] == ["https://www.cai.it/"]

    resp_missing = client.get("/bivacchi/inesistente")
    assert resp_missing.status_code == 404


def test_cors_allows_post_put_and_options(client: TestClient) -> None:
    for method in ("POST", "PUT"):
        resp = client.options(
            "/bivacchi",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": method,
                "Access-Control-Request-Headers": "Content-Type",
            },
        )
        assert resp.status_code == 200
        allow_methods = resp.headers.get("access-control-allow-methods", "")
        assert "POST" in allow_methods
        assert "PUT" in allow_methods
        assert "OPTIONS" in allow_methods


def test_create_bivacco_success_get_and_csv_append(
    client: TestClient,
    tmp_path: Path,
) -> None:
    csv_path = tmp_path / "bivacchi_manuali.csv"
    # Simula CSV esistente senza newline finale (come data/raw/bivacchi_manuali.csv)
    csv_path.write_text(
        "id,nome,gruppo_montuoso,comune,provincia,quota_m,posti_letto,lat,lon,acqua_vicina,stato,note_accesso,fonti_url\n"
        "bivacco-fanton,Bivacco Fratelli Fanton,Marmarole,Auronzo di Cadore,BL,2667,12,46.50573,12.34286,false,aperto,Note,https://www.cai.it/",
        encoding="utf-8",
    )

    payload = {
        "id": "bivacco-nuovo-test",
        "nome": "Bivacco Nuovo Test",
        "gruppo_montuoso": "Dolomiti Bellunesi",
        "comune": "Belluno",
        "provincia": "bl",
        "quota_m": 2150,
        "posti_letto": 6,
        "lat": 46.25,
        "lon": 12.15,
        "acqua_vicina": True,
        "stato": "aperto",
        "note_accesso": "Sentiero CAI 501, tratto esposto",
        "fonti_url": [
            "https://www.cai.it/",
            "https://www.example.org/bivacco",
        ],
    }

    create_resp = client.post("/bivacchi", json=payload)
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["id"] == "bivacco-nuovo-test"
    assert created["provincia"] == "BL"
    assert created["acqua_vicina"] is True
    assert created["stato"] == "aperto"
    assert created["fonti_url"] == [
        "https://www.cai.it/",
        "https://www.example.org/bivacco",
    ]

    get_resp = client.get("/bivacchi/bivacco-nuovo-test")
    assert get_resp.status_code == 200
    assert get_resp.json() == created

    # Verifica compatibilità della riga appesa con etl/load_csv_to_db.py
    reloaded_db = tmp_path / "reloaded.db"
    summary = load_csv_to_db(csv_path=csv_path, db_path=reloaded_db)
    assert summary.rows_read == 2
    assert summary.inserted == 2
    assert summary.discarded == []


def test_create_bivacco_duplicate_id_returns_409(
    client: TestClient,
    tmp_path: Path,
) -> None:
    csv_path = tmp_path / "bivacchi_manuali.csv"
    payload = {
        "id": "bivacco-fanton",
        "nome": "Duplicato Fanton",
        "gruppo_montuoso": "Marmarole",
        "comune": "Auronzo di Cadore",
        "provincia": "BL",
        "quota_m": 2667,
        "posti_letto": 12,
        "lat": 46.50573,
        "lon": 12.34286,
    }

    resp = client.post("/bivacchi", json=payload)
    assert resp.status_code == 409
    assert resp.json()["detail"] == "Bivacco 'bivacco-fanton' già esistente."
    assert not csv_path.exists()


@pytest.mark.parametrize(
    "invalid_payload",
    [
        # Campi obbligatori mancanti
        {"id": "bivacco-incompleto", "nome": "Incompleto"},
        # ID non valido (spazi/maiuscole)
        {
            "id": "Bivacco Non Valido",
            "nome": "Test",
            "gruppo_montuoso": "Marmarole",
            "comune": "Auronzo di Cadore",
            "provincia": "BL",
            "quota_m": 2000,
            "lat": 46.5,
            "lon": 12.3,
        },
        # Quota fuori range (> 4000) e provincia non valida
        {
            "id": "bivacco-quota-errata",
            "nome": "Test",
            "gruppo_montuoso": "Marmarole",
            "comune": "Auronzo di Cadore",
            "provincia": "B1",
            "quota_m": 5000,
            "lat": 46.5,
            "lon": 12.3,
        },
    ],
)
def test_create_bivacco_invalid_payload_returns_422(
    client: TestClient,
    invalid_payload: dict,
) -> None:
    resp = client.post("/bivacchi", json=invalid_payload)
    assert resp.status_code == 422


def test_update_bivacco_success_get_and_csv_sync(
    client: TestClient,
    tmp_path: Path,
) -> None:
    csv_path = tmp_path / "bivacchi_manuali.csv"
    csv_path.write_text(
        "id,nome,gruppo_montuoso,comune,provincia,quota_m,posti_letto,lat,lon,acqua_vicina,stato,note_accesso,fonti_url\n"
        "bivacco-fanton,Bivacco Fratelli Fanton,Marmarole,Auronzo di Cadore,BL,2667,12,46.50573,12.34286,false,aperto,Vecchia nota,https://www.cai.it/\n"
        "bivacco-bedin,Bivacco Margherita Bedin,Pale di San Lucano,Taibon Agordino,BL,2210,9,46.31334,11.97886,false,aperto,Nota Bedin,https://www.cai.it/",
        encoding="utf-8",
    )

    updated_payload = {
        "id": "bivacco-fanton",
        "nome": "Bivacco Fratelli Fanton (Aggiornato)",
        "gruppo_montuoso": "Marmarole",
        "comune": "Auronzo di Cadore",
        "provincia": "bl",
        "quota_m": 2670,
        "posti_letto": 10,
        "lat": 46.50573,
        "lon": 12.34286,
        "acqua_vicina": True,
        "stato": "in_manutenzione",
        "note_accesso": "Sentiero CAI 260 aggiornato",
        "fonti_url": [
            "https://www.cai.it/",
            "https://www.example.org/fanton",
        ],
    }

    put_resp = client.put("/bivacchi/bivacco-fanton", json=updated_payload)
    assert put_resp.status_code == 200
    updated = put_resp.json()
    assert updated["id"] == "bivacco-fanton"
    assert updated["nome"] == "Bivacco Fratelli Fanton (Aggiornato)"
    assert updated["provincia"] == "BL"
    assert updated["quota_m"] == 2670
    assert updated["posti_letto"] == 10
    assert updated["acqua_vicina"] is True
    assert updated["stato"] == "in_manutenzione"
    assert updated["fonti_url"] == [
        "https://www.cai.it/",
        "https://www.example.org/fanton",
    ]

    get_resp = client.get("/bivacchi/bivacco-fanton")
    assert get_resp.status_code == 200
    assert get_resp.json() == updated

    # Verifica aggiornamento riga nel CSV e compatibilità con ETL
    reloaded_db = tmp_path / "reloaded_put.db"
    summary = load_csv_to_db(csv_path=csv_path, db_path=reloaded_db)
    assert summary.rows_read == 2
    assert summary.inserted == 2
    assert summary.discarded == []


def test_update_bivacco_not_found_returns_404(client: TestClient) -> None:
    payload = {
        "id": "bivacco-inesistente",
        "nome": "Bivacco Inesistente",
        "gruppo_montuoso": "Marmarole",
        "comune": "Auronzo di Cadore",
        "provincia": "BL",
        "quota_m": 2000,
        "lat": 46.5,
        "lon": 12.3,
    }
    resp = client.put("/bivacchi/bivacco-inesistente", json=payload)
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Bivacco 'bivacco-inesistente' non trovato."


def test_update_bivacco_id_mismatch_returns_400(client: TestClient) -> None:
    payload = {
        "id": "bivacco-diverso",
        "nome": "Bivacco Fratelli Fanton",
        "gruppo_montuoso": "Marmarole",
        "comune": "Auronzo di Cadore",
        "provincia": "BL",
        "quota_m": 2667,
        "lat": 46.50573,
        "lon": 12.34286,
    }
    resp = client.put("/bivacchi/bivacco-fanton", json=payload)
    assert resp.status_code == 400
    assert resp.json()["detail"] == "L'id nel body deve corrispondere a quello nell'URL."


@pytest.mark.parametrize(
    "invalid_payload",
    [
        {"id": "bivacco-fanton", "nome": "Solo nome"},
        {
            "id": "bivacco-fanton",
            "nome": "Test",
            "gruppo_montuoso": "Marmarole",
            "comune": "Auronzo di Cadore",
            "provincia": "B1",
            "quota_m": 5000,
            "lat": 46.5,
            "lon": 12.3,
        },
    ],
)
def test_update_bivacco_invalid_payload_returns_422(
    client: TestClient,
    invalid_payload: dict,
) -> None:
    resp = client.put("/bivacchi/bivacco-fanton", json=invalid_payload)
    assert resp.status_code == 422


@pytest.mark.parametrize(
    ("bivacco_id", "provincia_input", "expected_provincia"),
    [
        ("bivacco-trentino-test", "tn", "TN"),
        ("bivacco-alto-adige-test", "bz", "BZ"),
        ("bivacco-pordenone-test", "pn", "PN"),
        ("bivacco-udine-test", "ud", "UD"),
        ("bivacco-gorizia-test", "go", "GO"),
        ("bivacco-trieste-test", "ts", "TS"),
    ],
)
def test_trentino_and_fvg_provinces_supported_in_crud_and_filter(
    client: TestClient,
    bivacco_id: str,
    provincia_input: str,
    expected_provincia: str,
) -> None:
    payload = {
        "id": bivacco_id,
        "nome": f"Bivacco {expected_provincia}",
        "gruppo_montuoso": "Dolomiti / Alpi Orientali",
        "comune": "Comune Test",
        "provincia": provincia_input,
        "quota_m": 2100,
        "posti_letto": 6,
        "lat": 46.30,
        "lon": 12.10,
    }

    create_resp = client.post("/bivacchi", json=payload)
    assert create_resp.status_code == 201
    assert create_resp.json()["provincia"] == expected_provincia

    filter_resp = client.get("/bivacchi", params={"provincia": provincia_input})
    assert filter_resp.status_code == 200
    assert [item["id"] for item in filter_resp.json()] == [bivacco_id]

    updated_payload = {**payload, "nome": f"Bivacco {expected_provincia} Aggiornato"}
    update_resp = client.put(f"/bivacchi/{bivacco_id}", json=updated_payload)
    assert update_resp.status_code == 200
    assert update_resp.json()["provincia"] == expected_provincia
    assert update_resp.json()["nome"] == f"Bivacco {expected_provincia} Aggiornato"


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_database_url_normalization_and_psycopg_connect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert normalize_database_url(None) is None
    assert normalize_database_url("   ") is None
    assert (
        normalize_database_url("postgres://user:pass@db.supabase.co:5432/postgres")
        == "postgresql://user:pass@db.supabase.co:5432/postgres"
    )
    assert (
        normalize_database_url("postgresql://user:pass@db.supabase.co:5432/postgres")
        == "postgresql://user:pass@db.supabase.co:5432/postgres"
    )
    with pytest.raises(ValueError):
        normalize_database_url("mysql://user:pass@localhost/db")

    captured: dict = {}

    class FakePgError(Exception):
        pass

    class FakePgIntegrityError(FakePgError):
        pass

    class FakePgConn:
        def execute(self, sql, params=()):
            return None

        def commit(self):
            pass

        def rollback(self):
            pass

        def close(self):
            captured["closed"] = True

    def fake_connect(dsn, **kwargs):
        captured["dsn"] = dsn
        captured["kwargs"] = kwargs
        return FakePgConn()

    fake_psycopg = types.ModuleType("psycopg")
    fake_psycopg.connect = fake_connect
    fake_psycopg.Error = FakePgError
    fake_psycopg.IntegrityError = FakePgIntegrityError

    fake_rows = types.ModuleType("psycopg.rows")
    fake_rows.dict_row = object()
    fake_psycopg.rows = fake_rows

    monkeypatch.setitem(sys.modules, "psycopg", fake_psycopg)
    monkeypatch.setitem(sys.modules, "psycopg.rows", fake_rows)
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgres://postgres:secret@aws-0-eu-central-1.pooler.supabase.com:5432/postgres",
    )

    with open_db_connection(database_url=get_database_url()) as db:
        assert db.is_postgres is True
        assert captured["dsn"].startswith("postgresql://")
        assert captured["kwargs"]["connect_timeout"] == 10
        assert captured["kwargs"]["row_factory"] is fake_rows.dict_row

    assert captured["closed"] is True


def test_postgres_mode_crud_and_never_writes_csv(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verifica CRUD su backend PostgreSQL simulato e divieto assoluto di scrittura CSV."""
    seed_db = tmp_path / "seed.db"
    seed_database(seed_db)
    csv_path = tmp_path / "bivacchi_manuali.csv"

    class FakePostgresIntegrityError(Exception):
        pass

    class FakePostgresCursor:
        def __init__(self, rows=None, rowcount: int = 0) -> None:
            self._rows = rows or []
            self.rowcount = rowcount

        def fetchall(self):
            return list(self._rows)

        def fetchone(self):
            return self._rows[0] if self._rows else None

    class FakePostgresConn:
        def __init__(self, sqlite_conn: sqlite3.Connection) -> None:
            self._sqlite = sqlite_conn

        def execute(self, sql: str, params=()):
            sql_sqlite = sql.replace("%s::jsonb", "?").replace("%s", "?")
            try:
                cur = self._sqlite.execute(sql_sqlite, params)
            except sqlite3.IntegrityError as exc:
                raise FakePostgresIntegrityError(str(exc)) from exc
            rows = [dict(r) for r in cur.fetchall()]
            for row in rows:
                if "acqua_vicina" in row and row["acqua_vicina"] is not None:
                    row["acqua_vicina"] = bool(row["acqua_vicina"])
            return FakePostgresCursor(rows=rows, rowcount=cur.rowcount)

        def commit(self) -> None:
            self._sqlite.commit()

        def rollback(self) -> None:
            self._sqlite.rollback()

        def close(self) -> None:
            self._sqlite.close()

    class FakePgDb(DatabaseConnection):
        @property
        def integrity_error_types(self):
            return (FakePostgresIntegrityError,)

    def override_get_db():
        raw = sqlite3.connect(seed_db, check_same_thread=False)
        raw.row_factory = sqlite3.Row
        db = FakePgDb(FakePostgresConn(raw), is_postgres=True)
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setenv("DATABASE_URL", "postgres://user:pass@localhost:5432/postgres")
    monkeypatch.setenv("SYNC_CSV_ON_WRITE", "true")
    monkeypatch.delenv("READ_ONLY_MODE", raising=False)

    assert get_sync_csv_on_write("postgresql://user:pass@localhost:5432/postgres") is False

    app.dependency_overrides[get_db_connection] = override_get_db
    app.dependency_overrides[get_csv_path] = lambda: csv_path
    app.dependency_overrides[get_database_url] = (
        lambda: "postgresql://user:pass@localhost:5432/postgres"
    )
    try:
        with TestClient(app) as pg_client:
            list_resp = pg_client.get("/bivacchi")
            assert list_resp.status_code == 200
            assert len(list_resp.json()) == 5

            payload = {
                "id": "bivacco-pg-test",
                "nome": "Bivacco Postgres",
                "gruppo_montuoso": "Lagorai",
                "comune": "Castello Tesino",
                "provincia": "TN",
                "quota_m": 2120,
                "posti_letto": 6,
                "lat": 46.15,
                "lon": 11.62,
                "acqua_vicina": True,
                "stato": "aperto",
                "note_accesso": "Sentiero 380",
                "fonti_url": ["https://www.cai.it/"],
            }
            post_resp = pg_client.post("/bivacchi", json=payload)
            assert post_resp.status_code == 201
            assert post_resp.json()["id"] == "bivacco-pg-test"
            assert post_resp.json()["acqua_vicina"] is True

            dup_resp = pg_client.post("/bivacchi", json=payload)
            assert dup_resp.status_code == 409

            updated = {**payload, "quota_m": 2135}
            put_resp = pg_client.put("/bivacchi/bivacco-pg-test", json=updated)
            assert put_resp.status_code == 200
            assert put_resp.json()["quota_m"] == 2135

            get_resp = pg_client.get("/bivacchi/bivacco-pg-test")
            assert get_resp.status_code == 200
            assert get_resp.json()["quota_m"] == 2135

            missing_resp = pg_client.get("/bivacchi/non-esiste")
            assert missing_resp.status_code == 404

            assert not csv_path.exists()
    finally:
        app.dependency_overrides.clear()


def test_sync_csv_on_write_disabled_on_sqlite(
    client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SYNC_CSV_ON_WRITE", "false")
    csv_path = tmp_path / "bivacchi_manuali.csv"

    payload = {
        "id": "bivacco-no-csv-sync",
        "nome": "Bivacco No CSV",
        "gruppo_montuoso": "Marmarole",
        "comune": "Auronzo di Cadore",
        "provincia": "BL",
        "quota_m": 2300,
        "posti_letto": 4,
        "lat": 46.50,
        "lon": 12.30,
    }
    post_resp = client.post("/bivacchi", json=payload)
    assert post_resp.status_code == 201
    assert not csv_path.exists()

    put_resp = client.put(
        "/bivacchi/bivacco-no-csv-sync",
        json={**payload, "quota_m": 2310},
    )
    assert put_resp.status_code == 200
    assert not csv_path.exists()


def test_read_only_mode_blocks_post_and_put(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("READ_ONLY_MODE", "true")

    assert client.get("/health").status_code == 200
    assert client.get("/bivacchi").status_code == 200
    assert client.get("/bivacchi/bivacco-fanton").status_code == 200

    payload = {
        "id": "bivacco-ro-test",
        "nome": "Bivacco Read Only",
        "gruppo_montuoso": "Marmarole",
        "comune": "Auronzo di Cadore",
        "provincia": "BL",
        "quota_m": 2100,
        "lat": 46.5,
        "lon": 12.3,
    }
    post_resp = client.post("/bivacchi", json=payload)
    assert post_resp.status_code == 403

    put_resp = client.put(
        "/bivacchi/bivacco-fanton",
        json={**payload, "id": "bivacco-fanton"},
    )
    assert put_resp.status_code == 403


def test_cors_origins_env_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    assert parse_cors_origins(None) == ["*"]
    assert parse_cors_origins("   ") == ["*"]
    assert parse_cors_origins("https://app.example.com, http://localhost:3000 ") == [
        "https://app.example.com",
        "http://localhost:3000",
    ]

    monkeypatch.setenv("CORS_ORIGINS", "https://bivacchi.vercel.app,http://localhost:3000")
    custom_app = create_app()
    with TestClient(custom_app) as custom_client:
        allowed = custom_client.options(
            "/bivacchi",
            headers={
                "Origin": "https://bivacchi.vercel.app",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert allowed.status_code == 200
        assert (
            allowed.headers.get("access-control-allow-origin")
            == "https://bivacchi.vercel.app"
        )

        disallowed = custom_client.options(
            "/bivacchi",
            headers={
                "Origin": "https://evil.example.com",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert disallowed.headers.get("access-control-allow-origin") is None


def test_serialize_and_row_to_bivacco_postgres_types() -> None:
    bivacco = Bivacco(
        id="bivacco-pg-types",
        nome="Bivacco Tipi",
        gruppo_montuoso="Dolomiti",
        comune="Belluno",
        provincia="BL",
        quota_m=2000,
        posti_letto=6,
        lat=46.2,
        lon=12.2,
        acqua_vicina=True,
        fonti_url=["https://www.cai.it/"],
    )
    pg_tuple = serialize_bivacco_row(bivacco, is_postgres=True)
    assert pg_tuple[9] is True

    sqlite_tuple = serialize_bivacco_row(bivacco, is_postgres=False)
    assert sqlite_tuple[9] == 1

    rebuilt = row_to_bivacco(
        {
            "id": "bivacco-pg-types",
            "nome": "Bivacco Tipi",
            "gruppo_montuoso": "Dolomiti",
            "comune": "Belluno",
            "provincia": "BL",
            "quota_m": 2000,
            "posti_letto": 6,
            "lat": 46.2,
            "lon": 12.2,
            "acqua_vicina": True,
            "stato": "aperto",
            "note_accesso": None,
            "fonti_url": ["https://www.cai.it/"],
        }
    )
    assert rebuilt == bivacco
