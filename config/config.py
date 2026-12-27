"""
Central configuration.

Loads settings from environment variables (.env) so no secrets live in code.
Everything the pipeline needs to know — API details, database connection,
and data-quality thresholds — is defined here in one place.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # reads the .env file into environment variables

# --- API (Open-Meteo Air Quality: free, no key needed) ---
# A constant, not an env variable: the address is neither secret nor
# environment-specific, so a stale .env must not be able to redirect the fetch.
API_BASE_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
API_TIMEZONE = "Europe/Zagreb"
API_TIMEOUT_SECONDS = 30

# Recent values can be corrected after publication, so every run re-fetches
# the last few days instead of only the newest one.
PAST_DAYS = 2

# Days counted from today, so 1 means today only. Without it the API adds several
# days of forecast. Today's remaining hours are still forecast values.
FORECAST_DAYS = 1

# City name -> (latitude, longitude)
CITIES = {
    "Zagreb": (45.8150, 15.9819),
    "Split": (43.5081, 16.4402),
    "Rijeka": (45.3271, 14.4422),
    "Osijek": (45.5550, 18.6955),
}

# Hourly variables requested for every city
POLLUTANTS = [
    "pm10",
    "pm2_5",
    "nitrogen_dioxide",
    "sulphur_dioxide",
    "ozone",
    "carbon_monoxide",
    "european_aqi",
]

# --- Raw layer ---
# Absolute path, so it does not depend on the directory a run starts from.
RAW_DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"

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
