-- Bring a raw_data table created in phase 3 in line with load/schema.sql.
-- Run ONCE per existing database; new databases get this from schema.sql.
-- The table was never written to, so NOT NULL needs no default for old rows.
-- If it does hold rows, ADD COLUMN fails and the whole migration rolls back.

BEGIN;

ALTER TABLE raw_data
    ADD COLUMN city TEXT NOT NULL,
    ALTER COLUMN fetched_at DROP DEFAULT,
    ALTER COLUMN payload TYPE JSON USING payload::json;

COMMIT;
