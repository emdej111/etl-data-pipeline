"""
ORCHESTRATION.

Runs the whole pipeline in order: extract -> transform -> load.
This is the single entry point you schedule (cron now, Airflow later).

PHASE 4 — tie the steps together, then schedule it.
"""

from extract.fetch_data import fetch_raw, save_raw
from transform.clean_data import clean
from load.load_data import load


def run():
    """Run the full ETL pipeline once."""
    print("1/3 Extracting...")
    raw = fetch_raw()
    save_raw(raw)

    print("2/3 Transforming...")
    df = clean(raw)

    print("3/3 Loading...")
    load(df)

    print("Pipeline finished successfully.")


if __name__ == "__main__":
    run()

# TODO (Phase 4 — scheduling):
# Option A (simple): a cron job, e.g. run daily at 07:00
#   0 7 * * *  cd /path/to/repo && python pipeline/run_pipeline.py
# Option B (Airflow): wrap run() in a DAG once you reach the Airflow module.
