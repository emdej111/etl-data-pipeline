# ETL Data Pipeline

An end-to-end ETL data pipeline, built while I learn data engineering.
It extracts data from a public API, cleans and transforms it, and loads it
into a PostgreSQL database — on a schedule, without duplicating data.

> **Work in progress.** I'm building this in phases as I move through the
> IBM Data Engineering Professional Certificate. Each phase adds one part of
> the pipeline.

## What it does

- **Extract** — fetches hourly air quality data (PM10, PM2.5, NO₂, SO₂, O₃, CO and the
  European AQI) for Zagreb, Split, Rijeka and Osijek from the
  [Open-Meteo Air Quality API](https://open-meteo.com/en/docs/air-quality-api)
- **Transform** — cleans and reshapes the data with pandas
- **Load** — stores it in PostgreSQL (separate raw and clean layers)
- **Schedule** — runs automatically and never duplicates rows

## About the data

**These are modelled values, not measurements.** Open-Meteo serves output from
the CAMS (Copernicus Atmosphere Monitoring Service) air quality models, not
readings from monitoring stations. Each value is a model estimate for a grid
cell near the city, so it can differ from what a local station reports.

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
- [ ] Phase 2 — Transform
- [ ] Phase 3 — Load
- [ ] Phase 4 — Scheduling
- [ ] Phase 5 — Data quality & idempotency

## How to run

*(will be completed as the project grows)*

1. `pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and fill in your values
3. `python -m pipeline.run_pipeline`

## About

Built by **Monika Jurak** while transitioning into data engineering.
Background: 3.5 years working with production Oracle databases; strongest in SQL.
