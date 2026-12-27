"""
ORCHESTRATION.

Runs the whole pipeline in order: extract -> store raw -> transform -> load.
This is the single entry point; .github/workflows/daily-pipeline.yml runs it
once a day.

Run from the project root with:  python -m pipeline.run_pipeline
"""

from datetime import datetime, timezone

from extract.fetch_data import fetch_raw, save_raw
from load.load_data import load, load_raw
from transform.clean_data import clean


def run() -> None:
    """
    Run the full ETL pipeline once.

    Errors are deliberately not caught: they must reach the scheduler as a
    non-zero exit code.
    """
    # One timestamp for the whole run, so files, raw rows and the forecast
    # cutoff agree. Taken before fetching: an hour that starts during the fetch
    # may still be a forecast in the response.
    fetched_at = datetime.now(timezone.utc)

    print("1/4 Extracting...")
    raw = fetch_raw()
    save_raw(raw, fetched_at=fetched_at)

    # Before transforming, so the responses survive if cleaning fails.
    print("2/4 Storing raw responses...")
    print(f"    {load_raw(raw, fetched_at)} responses stored")

    print("3/4 Transforming...")
    df = clean(raw, fetched_at)

    print("4/4 Loading...")
    print(f"    {load(df)} rows upserted")

    print("Pipeline finished successfully.")


if __name__ == "__main__":
    run()
