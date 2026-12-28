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

# Temporary failures are retried; the wait doubles each time (5, 10, 20 s).
API_MAX_ATTEMPTS = 4
API_RETRY_WAIT_SECONDS = 5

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

# --- Database (PostgreSQL on Neon) ---
# The whole address is a secret (it contains the password), so it only ever comes
# from the environment. There is no default: load must fail, not guess.
DATABASE_URL = os.getenv("DATABASE_URL")

# --- Data quality: hard limits (a violation stops the load) ---
# Units the clean table assumes, as Open-Meteo reports them.
EXPECTED_UNITS = {
    "time": "iso8601",
    **{name: "μg/m³" for name in POLLUTANTS},
    "european_aqi": "EAQI",
}

# Bounds of what is physically possible, NOT expected values and not taken from
# any official standard. Unusually high values are the job of the soft checks.
# The lower bound is 0 for all: a negative concentration does not exist.
HARD_MAX = {
    "pm10": 2000,
    "pm2_5": 1000,
    "nitrogen_dioxide": 1000,
    "sulphur_dioxide": 1500,
    "ozone": 800,
    "carbon_monoxide": 100_000,
    "european_aqi": 1000,
}

# --- Data quality: soft limits (a violation only prints a warning) ---
SOFT_MIN_ROW_SHARE = 0.9        # of the hours a fetch should contain
SOFT_MAX_AGE_HOURS = 3          # newest hour compared with the fetch time
SOFT_MAX_NULL_INCREASE = 0.10   # share of empty values above the usual share
SOFT_HIGH_FACTOR = 2            # times the 99th percentile of earlier values
SOFT_MIN_HISTORY_HOURS = 7 * 24  # per city; with less, "usual" means nothing
