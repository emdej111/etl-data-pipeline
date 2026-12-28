"""
ORCHESTRATION.

Runs the whole pipeline in order: extract -> store raw -> transform
(with the hard quality checks) -> soft quality checks -> load.
This is the single entry point; .github/workflows/daily-pipeline.yml runs it
once a day.

Run from the project root with:  python -m pipeline.run_pipeline
"""

from datetime import datetime, timezone

from extract.fetch_data import fetch_raw, save_raw
from load.load_data import load, load_raw
from quality.report import print_warning
from quality.soft_checks import cities_without_history, find_warnings, read_history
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

    print("1/5 Extracting...")
    raw = fetch_raw()
    save_raw(raw, fetched_at=fetched_at)

    # Before any check, so a rejected response is kept as evidence.
    print("2/5 Storing raw responses...")
    print(f"    {load_raw(raw, fetched_at)} responses stored")

    print("3/5 Transforming and validating...")
    df = clean(raw, fetched_at)

    print("4/5 Looking for unusual data...")
    history = read_history(fetched_at)
    warnings = find_warnings(df, fetched_at, history)
    for warning in warnings:
        print_warning(warning)
    print(f"    {len(warnings)} warnings in this step")
    if new := cities_without_history(df, history):
        print(f"    Not compared with earlier values yet (too few): {', '.join(new)}")

    print("5/5 Loading...")
    print(f"    {load(df)} rows upserted")

    print("Pipeline finished successfully.")


if __name__ == "__main__":
    run()
