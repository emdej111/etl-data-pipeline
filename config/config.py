"""
Central configuration.

Loads settings from environment variables (.env) so no secrets live in code.
Everything the pipeline needs to know — API details, database connection,
and data-quality thresholds — is defined here in one place.
"""

import os
from dotenv import load_dotenv

load_dotenv()  # reads the .env file into environment variables

# --- API ---
API_KEY = os.getenv("API_KEY")
API_BASE_URL = os.getenv("API_BASE_URL")

# --- Database (PostgreSQL) ---
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "pipeline")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD")

# SQLAlchemy connection string, built from the parts above
DB_URL = f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

# --- Data-quality thresholds (keep tuning values OUT of code logic) ---
# TODO: adjust these to your data. Example placeholders:
MIN_EXPECTED_ROWS = 1          # a run should fetch at least this many rows
# e.g. VALUE_MIN, VALUE_MAX = -50, 60   # plausible range for a temperature column
