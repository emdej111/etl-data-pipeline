"""Tests for the load step, against a temporary local PostgreSQL server."""

from collections.abc import Iterator
from datetime import date
from decimal import Decimal

import pandas as pd
import pytest
from sqlalchemy import Connection, text
from sqlalchemy.exc import DBAPIError

from config import config
from db_guard import is_local_url
from load.load_data import get_engine, load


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
