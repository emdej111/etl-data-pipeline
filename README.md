# ETL Data Pipeline

An end-to-end ETL data pipeline, built while I learn data engineering.
It extracts data from a public API, cleans and transforms it, and loads it
into a PostgreSQL database — on a daily schedule, without duplicating data.

> **Work in progress.** I'm building this in phases as I move through the
> IBM Data Engineering Professional Certificate. Each phase adds one part of
> the pipeline.

## What it does

- **Extract** — fetches hourly air quality data (PM10, PM2.5, NO₂, SO₂, O₃, CO and the
  European AQI) for Zagreb, Split, Rijeka and Osijek from the
  [Open-Meteo Air Quality API](https://open-meteo.com/en/docs/air-quality-api).
  Temporary failures are retried with a growing wait; if the last attempt fails, so
  does the whole run
- **Transform** — builds one row per city and UTC hour (`hour_utc`) with pandas, drops
  forecast hours, and leaves gaps empty instead of filling them
- **Validate** — stops on invalid data and warns about unusual data
  (see [Data quality](#data-quality))
- **Load** — upserts it into the PostgreSQL table `clean_data`, so re-running never
  duplicates rows. Every raw response is also stored unchanged in `raw_data`, with its
  city and fetch time (and as a JSON file in `data/raw/` for local work)
- **Schedule** — a GitHub Actions workflow runs the pipeline once a day

## About the data

**These are modelled values, not measurements.** Open-Meteo serves output from
the CAMS (Copernicus Atmosphere Monitoring Service) air quality models, not
readings from monitoring stations. Each value is a model estimate for a grid
cell near the city, so it can differ from what a local station reports.

### Units

The clean table has one column per pollutant, so the units are listed here:

| Column | Meaning | Unit |
|---|---|---|
| `pm10` | Particulate matter up to 10 µm | μg/m³ |
| `pm2_5` | Particulate matter up to 2.5 µm | μg/m³ |
| `nitrogen_dioxide` | Nitrogen dioxide (NO₂) | μg/m³ |
| `sulphur_dioxide` | Sulphur dioxide (SO₂) | μg/m³ |
| `ozone` | Ozone (O₃) | μg/m³ |
| `carbon_monoxide` | Carbon monoxide (CO) | μg/m³ |
| `european_aqi` | European Air Quality Index | index value, no unit |

## Data quality

No check ever repairs a value: a problem is reported, not patched.

**Hard checks** mean the data is invalid. The run fails with a message naming the city
and hour, and nothing is written to `clean_data`. The raw response is stored in
`raw_data` *before* the checks, so what the API sent is kept as evidence. They fail on:

- a negative value, or one above the limit below
- a unit in the response that differs from the table above
- a row without a city or an hour
- contradicting values for the same city and hour in one fetch, because it is unknown
  which one is right

| Column | Upper hard limit |
|---|---|
| `pm10` | 2000 μg/m³ |
| `pm2_5` | 1000 μg/m³ |
| `nitrogen_dioxide` | 1000 μg/m³ |
| `sulphur_dioxide` | 1500 μg/m³ |
| `ozone` | 800 μg/m³ |
| `carbon_monoxide` | 100000 μg/m³ |
| `european_aqi` | 1000 (index) |

These limits mark what is physically possible, **not** what is expected. I chose them for
this project; they do not come from an official standard. Anything that is merely higher
than expected is the job of the soft checks.

**Soft checks** mean the data looks unusual. The run prints a warning (on GitHub also
shown on the run's page) and continues. They warn, per city, when:

- fewer than 90% of the hours the fetch should contain have data
- the newest hour is more than 3 hours older than the fetch
- the share of empty values of a pollutant is over 10 percentage points above its usual share
- a value is more than twice the 99th percentile of earlier values

Exact duplicates and hours without a single value are dropped, always with a warning that
gives the count per city, even if it is only one. Forecast hours are also left out, by
design and without a warning, because every fetch contains them.

"Usual" and "earlier" come from the hours already in `clean_data` before the current
fetch, so these two checks sharpen as data accumulates. Until a city has 7 days of such
history, its values are not checked for being unusually high, and its usual share of
empty values is taken as 0%. All thresholds are in [`config.py`](config/config.py).

## Architecture

```
API  ->  Extract  ->  Transform  ->  Load  ->  Scheduled
        (Python)     (pandas)     (Postgres)
```

## Tech stack

Python · pandas · PostgreSQL · SQLAlchemy · Airflow *(later)*

## Progress

- [x] Project setup
- [x] Phase 1 — Extract
- [x] Phase 2 — Transform
- [x] Phase 3 — Load
- [x] Phase 4 — Scheduling
- [x] Phase 5 — Data quality checks & idempotency

## How to run

*(will be completed as the project grows)*

1. `pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and set `DATABASE_URL` to your PostgreSQL address
   (tables are created on the first run)
3. `python -m pipeline.run_pipeline`

A database created before phase 4 needs `load/migrations/001_raw_data_city_and_json.sql`
once, before the next run.

## Scheduled runs

[`daily-pipeline.yml`](.github/workflows/daily-pipeline.yml) runs the pipeline every day
at 05:17 UTC. To start it by hand: **Actions → Daily pipeline → Run workflow**.

- GitHub runs schedules only from the default branch (`main`).
- The database address comes from the repository secret `DATABASE_URL`.
- If the pipeline fails, the workflow fails too, and GitHub notifies the person who last
  edited the schedule (depending on their notification settings).

**GitHub switches the schedule off after 60 days without repository activity** (this
applies to public repositories). No run then means no failure and no failure
notification, so check the Actions tab if new data stops arriving. To switch it back on:
**Actions → Daily pipeline → Enable workflow**, or
`gh workflow enable daily-pipeline.yml`.

## Tests

Run `pytest`. The tests never touch the real database: they start a temporary
PostgreSQL server on localhost (its binaries must be installed) and refuse to
run if the active `DATABASE_URL` points anywhere else. `.env` is ignored.

GitHub Actions runs them on every push and on every pull request to `main`
([`tests.yml`](.github/workflows/tests.yml)), without access to the database secret.

## About

Built by **Monika Jurak** while transitioning into data engineering.
Background: 3.5 years working with production Oracle databases; strongest in SQL.
