"""
TRANSFORM step.

Turns the raw Open-Meteo responses into one tidy table: one row per city and
hour, one column per pollutant. The values are CAMS model output, not station
measurements.

Run on its own (newest raw files) with:  python -m transform.clean_data
"""

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from config import config
from quality.hard_checks import check_keys, check_units, check_values
from quality.report import print_warning

RAW_TIMESTAMP_FORMAT = "%Y-%m-%dT%H%M%SZ"  # as written by extract.save_raw()

# European AQI bands from the Open-Meteo docs; each upper bound is inclusive.
AQI_BOUNDS = [-1, 20, 40, 60, 80, 100, float("inf")]
AQI_LABELS = ["good", "fair", "moderate", "poor", "very poor", "extremely poor"]


def _city_frame(city: str, body: bytes) -> pd.DataFrame:
    """Turn one raw response into rows with a UTC hour and numeric columns."""
    payload = json.loads(body)
    hourly = payload["hourly"]
    df = pd.DataFrame({name: hourly[name] for name in ["time", *config.POLLUTANTS]})

    # Open-Meteo applies ONE fixed offset to the whole response, even across a
    # clock change. Converting via the "Europe/Zagreb" zone would therefore
    # shift some hours, so subtract the offset the response itself reports.
    offset = pd.Timedelta(seconds=payload["utc_offset_seconds"])
    hour_utc = (pd.to_datetime(df.pop("time")) - offset).dt.tz_localize("UTC")
    df.insert(0, "city", city)
    df.insert(1, "hour_utc", hour_utc)

    # An unexpected non-numeric value raises here instead of becoming a gap.
    df[config.POLLUTANTS] = df[config.POLLUTANTS].apply(pd.to_numeric).astype("float64")
    return df


def _drop_reported(df: pd.DataFrame, drop: pd.Series, reason: str) -> pd.DataFrame:
    """Drop the marked rows and print how many were dropped for each city."""
    for city, count in df.loc[drop, "city"].value_counts(sort=False).items():
        print_warning(f"{city}: {count} {reason}")
    return df[~drop]


def clean(raw: dict[str, bytes], fetched_at: datetime | None = None) -> pd.DataFrame:
    """
    Turn {city: raw response body} into a clean DataFrame.

    Hours after `fetched_at` (default: now) are forecast and are dropped. Pass
    the original fetch time when cleaning older raw files, otherwise hours that
    were still forecast at that time would be kept.

    Gaps stay empty rather than being filled, because a filled value would be
    invented. Only exact copies and rows without a single value are dropped, and
    the number dropped is always printed for each city.

    Invalid data raises DataQualityError; it is never repaired here.
    """
    if not raw:
        raise ValueError("No raw data to clean")
    cutoff = pd.Timestamp(fetched_at or datetime.now(timezone.utc))
    check_units(raw)

    df = pd.concat([_city_frame(city, body) for city, body in raw.items()])
    # Before filtering: a row without an hour would silently fail the comparison.
    check_keys(df)
    df = _drop_reported(df, df.duplicated(), "exact duplicate row(s) dropped")
    df = df[df["hour_utc"] <= cutoff]
    check_values(df)
    no_values = df[config.POLLUTANTS].isna().all(axis=1)
    df = _drop_reported(df, no_values, "hour(s) without any value dropped")

    empty = [city for city in raw if city not in set(df["city"])]
    if empty:
        raise ValueError(f"No usable rows left after cleaning for: {', '.join(empty)}")

    # The calendar day people in the city lived through (real clock changes).
    df.insert(2, "local_date", df["hour_utc"].dt.tz_convert(config.API_TIMEZONE).dt.date)
    df["aqi_category"] = pd.cut(
        df["european_aqi"], bins=AQI_BOUNDS, labels=AQI_LABELS
    ).astype("object")
    return df.sort_values(["city", "hour_utc"], ignore_index=True)


def read_latest_raw(directory: Path | None = None) -> tuple[dict[str, bytes], datetime]:
    """Return the newest saved fetch as ({city: body}, fetch time)."""
    directory = directory or config.RAW_DATA_DIR
    stamps = [path.stem.rsplit("_", 1)[1] for path in directory.glob("*_*.json")]
    if not stamps:
        raise FileNotFoundError(f"No raw files in {directory}; run extract first")

    latest = max(stamps)  # the format sorts chronologically
    raw = {
        city: (directory / f"{city.lower()}_{latest}.json").read_bytes()
        for city in config.CITIES
    }
    fetched_at = datetime.strptime(latest, RAW_TIMESTAMP_FORMAT).replace(tzinfo=timezone.utc)
    return raw, fetched_at


if __name__ == "__main__":
    cleaned = clean(*read_latest_raw())
    print(cleaned)
    print(cleaned.dtypes)
