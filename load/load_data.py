"""
LOAD step.

Writes the cleaned DataFrame into PostgreSQL.

PHASE 3 — build with the SQL/database modules (you'll move fast here).
PHASE 5 — make it idempotent (re-running must not create duplicates).
"""

from sqlalchemy import create_engine
from config import config


def get_engine():
    """Create a SQLAlchemy engine from the DB_URL in config."""
    return create_engine(config.DB_URL)


def load(df, table="clean_data"):
    """
    Insert the cleaned DataFrame into the database.

    TODO (Phase 3):
    - engine = get_engine()
    - df.to_sql(table, engine, if_exists="append", index=False)

    TODO (Phase 5 — idempotency):
    - Instead of a plain append, use an UPSERT (INSERT ... ON CONFLICT DO NOTHING /
      DO UPDATE) on the UNIQUE key defined in schema.sql, so re-running the same
      day does not duplicate rows.
    """
    # TODO: implement
    raise NotImplementedError
