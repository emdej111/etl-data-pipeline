"""
LOAD step.

Writes the raw responses and the cleaned DataFrame into PostgreSQL. Re-running is
safe: a clean row that already exists for the same city and hour is updated, never
duplicated. Raw responses are a history, so every fetch adds its own rows.

Run on its own (newest raw files) with:  python -m load.load_data
"""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import pandas as pd
from sqlalchemy import Connection, Engine, column, create_engine, func, make_url, table, text
from sqlalchemy.dialects.postgresql import insert

from config import config

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
KEY_COLUMNS = ["city", "hour_utc"]
VALUE_COLUMNS = ["local_date", *config.POLLUTANTS, "aqi_category"]
CLEAN_TABLE = table(
    "clean_data", *(column(name) for name in [*KEY_COLUMNS, *VALUE_COLUMNS, "updated_at"])
)


def get_engine() -> Engine:
    """Create a SQLAlchemy engine from DATABASE_URL."""
    if not config.DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not set; add it to .env (see .env.example)")
    # Name the driver explicitly: SQLAlchemy's default for plain postgresql://
    # depends on its version, and requirements.txt installs psycopg2.
    url = make_url(config.DATABASE_URL).set(drivername="postgresql+psycopg2")
    return create_engine(url)


@contextmanager
def _transaction() -> Iterator[Connection]:
    """Open one transaction in which the tables are guaranteed to exist."""
    engine = get_engine()
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(SCHEMA_PATH.read_text(encoding="utf-8"))
            yield connection
    finally:
        engine.dispose()


def load_raw(raw: dict[str, bytes], fetched_at: datetime) -> int:
    """
    Store every {city: response body} unchanged in raw_data; return the count.

    Uses its own transaction, so the raw rows stay even if a later step fails.
    """
    if not raw:
        raise ValueError("Nothing to load: there are no raw responses")

    # Sent as text: parsing and re-serialising would no longer be an exact copy.
    records = [
        {"city": city, "fetched_at": fetched_at, "payload": body.decode("utf-8")}
        for city, body in raw.items()
    ]
    statement = text(
        "INSERT INTO raw_data (city, fetched_at, payload) "
        "VALUES (:city, :fetched_at, CAST(:payload AS JSON))"
    )
    with _transaction() as connection:
        connection.execute(statement, records)
    return len(records)


def load(df: pd.DataFrame) -> int:
    """
    Upsert the cleaned DataFrame into clean_data and return the row count.

    The newest fetch wins, because the API corrects recent values afterwards.
    Everything runs in one transaction, so a failure leaves nothing half-written.
    """
    if df.empty:
        raise ValueError("Nothing to load: the cleaned data is empty")

    rows = df[[*KEY_COLUMNS, *VALUE_COLUMNS]].astype(object)
    # NaN would be stored as the number NaN; a gap has to be NULL.
    records = rows.where(rows.notna(), None).to_dict("records")

    # All rows in one statement: sent one by one, each would wait for its own reply
    # from the server. A key repeated within df is an error here; clean() rules it out.
    statement = insert(CLEAN_TABLE).values(records)
    statement = statement.on_conflict_do_update(
        index_elements=KEY_COLUMNS,
        set_={
            **{name: statement.excluded[name] for name in VALUE_COLUMNS},
            "updated_at": func.now(),
        },
    )

    with _transaction() as connection:
        connection.execute(statement)
    return len(records)


if __name__ == "__main__":
    from transform.clean_data import clean, read_latest_raw

    print(f"Loaded {load(clean(*read_latest_raw()))} rows.")
