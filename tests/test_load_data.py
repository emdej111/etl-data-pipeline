"""Tests for the load step, against a temporary local PostgreSQL server."""

from collections.abc import Iterator
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import Connection, Engine, event, text
from sqlalchemy.exc import DBAPIError

from config import config
from db_guard import is_local_url
from load.load_data import SCHEMA_PATH, get_engine, load, load_raw


@pytest.fixture
def database(postgres_url: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[Connection]:
    """Point the code at the temporary server, starting without any tables."""
    monkeypatch.setattr(config, "DATABASE_URL", postgres_url)
    engine = get_engine().execution_options(isolation_level="AUTOCOMMIT")
    with engine.connect() as connection:
        connection.execute(text("DROP TABLE IF EXISTS clean_data, raw_data"))
        yield connection
    engine.dispose()


def make_df(city: str = "Zagreb", hours: int = 2, **overrides: object) -> pd.DataFrame:
    """Build a DataFrame shaped like the output of transform.clean()."""
    df = pd.DataFrame({
        "city": city,
        "hour_utc": pd.date_range("2026-12-24T23:00", periods=hours, freq="h", tz="UTC"),
        "local_date": date(2026, 12, 25),
        **{name: 43.6 for name in config.POLLUTANTS},
        "aqi_category": "moderate",
    })
    return df.assign(**overrides)


def count(database: Connection) -> int:
    return database.execute(text("SELECT count(*) FROM clean_data")).scalar_one()


def test_load_creates_tables_and_stores_values(database: Connection) -> None:
    assert load(make_df()) == 2

    row = database.execute(text("SELECT * FROM clean_data ORDER BY hour_utc")).first()
    assert row.city == "Zagreb"
    assert row.hour_utc == pd.Timestamp("2026-12-24T23:00", tz="UTC")
    assert row.local_date == date(2026, 12, 25)
    assert row.pm10 == Decimal("43.6")
    assert row.aqi_category == "moderate"


def test_all_rows_are_sent_in_one_statement(database: Connection) -> None:
    inserts = []

    def record(_conn, _cursor, statement: str, _params, _context, executemany: bool) -> None:
        if statement.startswith("INSERT INTO clean_data"):
            inserts.append(executemany)

    event.listen(Engine, "before_cursor_execute", record)
    try:
        assert load(make_df(hours=200)) == 200
    finally:
        event.remove(Engine, "before_cursor_execute", record)
    assert inserts == [False]
    assert count(database) == 200


def test_rerun_does_not_duplicate(database: Connection) -> None:
    load(make_df())
    load(make_df())
    assert count(database) == 2


def test_rerun_updates_corrected_values(database: Connection) -> None:
    load(make_df())
    before = database.execute(text("SELECT * FROM clean_data ORDER BY hour_utc")).first()
    load(make_df(pm10=50.0, aqi_category="poor"))
    after = database.execute(text("SELECT * FROM clean_data ORDER BY hour_utc")).first()

    assert (after.pm10, after.aqi_category) == (50, "poor")
    assert after.created_at == before.created_at
    assert after.updated_at > before.updated_at


def test_same_hour_in_two_cities_is_two_rows(database: Connection) -> None:
    load(pd.concat([make_df("Zagreb", 1), make_df("Split", 1)]))
    assert count(database) == 2


def test_gaps_are_stored_as_null(database: Connection) -> None:
    load(make_df(ozone=float("nan"), aqi_category=None))
    nulls = "SELECT count(*) FROM clean_data WHERE ozone IS NULL AND aqi_category IS NULL"
    assert database.execute(text(nulls)).scalar_one() == 2


def test_failed_load_writes_nothing(database: Connection) -> None:
    load(make_df(hours=1))
    bad = make_df(hours=3)
    bad["pm10"] = [1.0, 2.0, "broken"]
    with pytest.raises(DBAPIError):
        load(bad)
    assert count(database) == 1
    assert database.execute(text("SELECT pm10 FROM clean_data")).scalar_one() == Decimal("43.6")


FETCHED_AT = datetime(2026, 12, 27, 5, 17, tzinfo=timezone.utc)
# Odd spacing, key order, a repeated key and "μ": JSONB would change all but the last.
RAW_BODY = '{"z": 1,   "a": "μg/m³",\n "a": 1.50}'.encode()


def test_raw_response_is_stored_exactly(database: Connection) -> None:
    assert load_raw({"Zagreb": RAW_BODY, "Split": b"{}"}, FETCHED_AT) == 2

    query = "SELECT city, fetched_at, payload::text AS body FROM raw_data ORDER BY id"
    first, second = database.execute(text(query)).all()
    assert (first.city, first.fetched_at) == ("Zagreb", FETCHED_AT)
    assert first.body.encode() == RAW_BODY
    assert second.city == "Split"


def test_every_fetch_is_kept(database: Connection) -> None:
    load_raw({"Zagreb": RAW_BODY}, FETCHED_AT)
    load_raw({"Zagreb": RAW_BODY}, FETCHED_AT)
    assert database.execute(text("SELECT count(*) FROM raw_data")).scalar_one() == 2


def test_no_raw_responses_is_an_error() -> None:
    with pytest.raises(ValueError, match="no raw responses"):
        load_raw({}, FETCHED_AT)


def test_migration_matches_schema(database: Connection) -> None:
    columns = text(
        "SELECT column_name, data_type, is_nullable, column_default "
        "FROM information_schema.columns WHERE table_name = 'raw_data' ORDER BY column_name"
    )
    # raw_data as phase 3 created it
    database.execute(text(
        "CREATE TABLE raw_data (id SERIAL PRIMARY KEY, "
        "fetched_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), payload JSONB NOT NULL)"
    ))
    migration: Path = SCHEMA_PATH.parent / "migrations" / "001_raw_data_city_and_json.sql"
    database.exec_driver_sql(migration.read_text(encoding="utf-8"))
    migrated = database.execute(columns).all()

    database.execute(text("DROP TABLE raw_data"))
    database.exec_driver_sql(SCHEMA_PATH.read_text(encoding="utf-8"))
    assert migrated == database.execute(columns).all()


def test_empty_data_is_an_error() -> None:
    with pytest.raises(ValueError, match="Nothing to load"):
        load(make_df().iloc[0:0])


def test_missing_database_url_is_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "DATABASE_URL", None)
    with pytest.raises(RuntimeError, match="DATABASE_URL is not set"):
        load(make_df())


@pytest.mark.parametrize(("url", "expected"), [
    ("postgresql://u:p@localhost:5432/db", True),
    ("postgresql://u:p@127.0.0.1/db", True),
    ("postgresql://u:p@[::1]/db", True),
    ("postgresql://u:p@db.example.com/db?sslmode=require", False),
    ("postgresql://u:p@localhost.example.com/db", False),
    ("postgresql://localhost:p@db.example.com/localhost", False),
    ("postgresql://u:p@localhost/db?host=db.example.com", False),
    ("postgresql:///db", False),
    ("not a url", False),
    ("", False),
])
def test_guard_accepts_only_localhost(url: str, expected: bool) -> None:
    assert is_local_url(url) is expected
