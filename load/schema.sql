-- DATABASE SCHEMA
-- Two layers on purpose: a "raw" landing table and a "clean" production table.
-- Applied on every load, so each statement must be safe to repeat.
-- IF NOT EXISTS does not alter an existing table: column changes need a
-- migration (see load/migrations/).

-- Raw landing table: one row per city and fetch, never updated.
-- JSON, not JSONB: JSONB drops the original whitespace, key order and repeated keys.
CREATE TABLE IF NOT EXISTS raw_data (
    id          SERIAL PRIMARY KEY,
    city        TEXT NOT NULL,
    fetched_at  TIMESTAMPTZ NOT NULL,
    payload     JSON NOT NULL
);

-- Clean production table: one row per city and hour.
-- Values are CAMS model output, not station measurements. NULL means the API had
-- no value. Pollutants are in μg/m³; european_aqi is an index without a unit.
CREATE TABLE IF NOT EXISTS clean_data (
    id                SERIAL PRIMARY KEY,
    city              TEXT NOT NULL,
    hour_utc          TIMESTAMPTZ NOT NULL,
    local_date        DATE NOT NULL,          -- calendar day in Croatia
    pm10              NUMERIC,
    pm2_5             NUMERIC,
    nitrogen_dioxide  NUMERIC,
    sulphur_dioxide   NUMERIC,
    ozone             NUMERIC,
    carbon_monoxide   NUMERIC,
    european_aqi      NUMERIC,
    aqi_category      TEXT,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- Idempotency: load_data.py upserts on this key (ON CONFLICT DO UPDATE).
    UNIQUE (city, hour_utc)
);
