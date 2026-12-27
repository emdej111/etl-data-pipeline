"""
LOAD step.

Writes the cleaned DataFrame into PostgreSQL. Re-running is safe: a row that
already exists for the same city and hour is updated, never duplicated.

Run on its own (newest raw files) with:  python -m load.load_data
"""

from pathlib import Path

import pandas as pd
from sqlalchemy import Engine, column, create_engine, func, make_url, table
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

    statement = insert(CLEAN_TABLE)
    statement = statement.on_conflict_do_update(
        index_elements=KEY_COLUMNS,
        set_={
            **{name: statement.excluded[name] for name in VALUE_COLUMNS},
            "updated_at": func.now(),
        },
    )

    engine = get_engine()
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(SCHEMA_PATH.read_text(encoding="utf-8"))
            connection.execute(statement, records)
    finally:
        engine.dispose()
    return len(records)


if __name__ == "__main__":
    from transform.clean_data import clean, read_latest_raw

    print(f"Loaded {load(clean(*read_latest_raw()))} rows.")
