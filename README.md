# ETL Data Pipeline

An end-to-end ETL data pipeline, built while I learn data engineering.
It extracts data from a public API, cleans and transforms it, and loads it
into a PostgreSQL database — on a schedule, without duplicating data.

> **Work in progress.** I'm building this in phases as I move through the
> IBM Data Engineering Professional Certificate. Each phase adds one part of
> the pipeline.

## What it does

- **Extract** — fetches [WHAT DATA] from [SOURCE / API]
- **Transform** — cleans and reshapes the data with pandas
- **Load** — stores it in PostgreSQL (separate raw and clean layers)
- **Schedule** — runs automatically and never duplicates rows

## Architecture

```
API  ->  Extract  ->  Transform  ->  Load  ->  Scheduled
        (Python)     (pandas)     (Postgres)
```

## Tech stack

Python · pandas · PostgreSQL · SQLAlchemy · Airflow *(later)*

## Progress

- [x] Project setup
- [ ] Phase 1 — Extract
- [ ] Phase 2 — Transform
- [ ] Phase 3 — Load
- [ ] Phase 4 — Scheduling
- [ ] Phase 5 — Data quality & idempotency

## How to run

*(will be completed as the project grows)*

1. `pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and fill in your values
3. `python pipeline/run_pipeline.py`

## About

Built by **Monika Jurak** while transitioning into data engineering.
Background: 3.5 years working with production Oracle databases; strongest in SQL.
