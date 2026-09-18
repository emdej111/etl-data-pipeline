"""
TRANSFORM step.

Takes the raw data, cleans it, and reshapes it into tidy rows ready for the
database. This is where pandas does the work.

PHASE 2 — build this while doing the Python/pandas modules of the course.
"""

import pandas as pd


def clean(raw):
    """
    Turn raw API data into a clean pandas DataFrame.

    TODO (Phase 2):
    - Load `raw` into a DataFrame (pd.DataFrame / pd.json_normalize).
    - Drop duplicates.
    - Fix data types (dates -> datetime, numbers -> numeric).
    - Handle missing values (drop or fill — decide per column).
    - Add derived columns you'll want later (e.g. date, category).
    - Keep only the columns you actually need.
    - return the cleaned DataFrame.
    """
    # TODO: implement
    raise NotImplementedError


if __name__ == "__main__":
    import json
    with open("data/raw.json") as f:
        raw = json.load(f)
    df = clean(raw)
    print(df.head())
