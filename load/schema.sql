-- DATABASE SCHEMA
-- Two layers on purpose: a "raw" landing table and a "clean" production table.
-- Recruiters like seeing this staging-vs-production separation.
--
-- PHASE 3 — you're strong here (DBA background). Design the columns to match
-- your cleaned DataFrame.

-- Raw landing table: store data close to how it arrived.
CREATE TABLE IF NOT EXISTS raw_data (
    id          SERIAL PRIMARY KEY,
    fetched_at  TIMESTAMP DEFAULT NOW(),
    payload     JSONB          -- store the raw JSON as-is
);

-- Clean production table: one row per record, typed and tidy.
-- TODO (Phase 3): replace these example columns with your real ones.
CREATE TABLE IF NOT EXISTS clean_data (
    id           SERIAL PRIMARY KEY,
    -- example columns — change to match your data:
    record_date  DATE,
    name         TEXT,
    value        NUMERIC,
    created_at   TIMESTAMP DEFAULT NOW(),

    -- Idempotency (Phase 5): a unique key so re-runs don't duplicate rows.
    -- TODO: pick the natural key of your data, e.g. (record_date, name)
    UNIQUE (record_date, name)
);
