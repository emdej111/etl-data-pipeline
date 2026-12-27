"""Tests for the transform step, on small hand-made raw responses."""

import json
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

from config import config
from transform.clean_data import clean, read_latest_raw

LATER = datetime(2027, 1, 1, tzinfo=timezone.utc)


def make_body(times: list[str], offset: int = 3600, **overrides: list) -> bytes:
    """Build a raw response; every pollutant is 10 unless overridden."""
    hourly = {"time": times, **{name: [10] * len(times) for name in config.POLLUTANTS}}
    return json.dumps({"utc_offset_seconds": offset, "hourly": {**hourly, **overrides}}).encode()


def utc(text: str) -> pd.Timestamp:
    return pd.Timestamp(text, tz="UTC")


def test_one_typed_row_per_city_and_hour() -> None:
    body = make_body(["2026-12-25T00:00", "2026-12-25T01:00"])
    df = clean({"Zagreb": body, "Split": body}, LATER)

    assert list(df.columns) == [
        "city", "hour_utc", "local_date", *config.POLLUTANTS, "aqi_category",
    ]
    assert list(df["city"]) == ["Split", "Split", "Zagreb", "Zagreb"]
    assert str(df["hour_utc"].dt.tz) == "UTC"
    assert all(df[name].dtype == "float64" for name in config.POLLUTANTS)


def test_local_time_becomes_utc_and_keeps_the_local_date() -> None:
    df = clean({"Zagreb": make_body(["2026-12-25T00:00"])}, LATER)

    assert df.loc[0, "hour_utc"] == utc("2026-12-24T23:00")
    assert df.loc[0, "local_date"] == date(2026, 12, 25)


def test_fixed_offset_is_used_across_a_clock_change() -> None:
    # Summer time ended on 2026-10-25, but the API reports +1h for all rows.
    times = ["2026-10-24T12:00", "2026-10-25T02:00", "2026-10-26T12:00"]
    df = clean({"Zagreb": make_body(times)}, LATER)

    assert list(df["hour_utc"]) == [
        utc("2026-10-24T11:00"), utc("2026-10-25T01:00"), utc("2026-10-26T11:00"),
    ]


def test_forecast_hours_are_dropped() -> None:
    body = make_body(["2026-12-27T20:00", "2026-12-27T21:00"])
    df = clean({"Zagreb": body}, datetime(2026, 12, 27, 19, 30, tzinfo=timezone.utc))

    assert list(df["hour_utc"]) == [utc("2026-12-27T19:00")]


def test_gaps_stay_empty_and_fully_empty_rows_are_dropped() -> None:
    gaps = {name: [10, None] for name in config.POLLUTANTS}
    gaps["ozone"] = gaps["european_aqi"] = [None, None]
    df = clean({"Zagreb": make_body(["2026-12-25T00:00", "2026-12-25T01:00"], **gaps)}, LATER)

    assert len(df) == 1
    assert pd.isna(df.loc[0, "ozone"])
    assert pd.isna(df.loc[0, "aqi_category"])
    assert df.loc[0, "pm10"] == 10


def test_exact_duplicates_are_dropped() -> None:
    assert len(clean({"Zagreb": make_body(["2026-12-25T00:00"] * 2)}, LATER)) == 1


def test_conflicting_duplicates_are_an_error() -> None:
    body = make_body(["2026-12-25T00:00"] * 2, pm10=[1, 2])
    with pytest.raises(ValueError, match="Zagreb: conflicting values"):
        clean({"Zagreb": body}, LATER)


def test_non_numeric_value_is_an_error() -> None:
    with pytest.raises(ValueError):
        clean({"Zagreb": make_body(["2026-12-25T00:00"], pm10=["n/a"])}, LATER)


def test_city_left_without_rows_is_an_error() -> None:
    raw = {
        "Zagreb": make_body(["2026-12-25T00:00"]),
        "Split": make_body(["2027-05-01T00:00"]),
    }
    with pytest.raises(ValueError, match="No usable rows.*Split"):
        clean(raw, LATER)
    with pytest.raises(ValueError, match="No raw data"):
        clean({}, LATER)


def test_aqi_category_boundaries() -> None:
    values = [0, 20, 21, 40, 60, 80, 100, 101]
    times = [f"2026-12-25T{hour:02}:00" for hour in range(len(values))]
    df = clean({"Zagreb": make_body(times, european_aqi=values)}, LATER)

    assert list(df["aqi_category"]) == [
        "good", "good", "fair", "fair", "moderate", "poor", "very poor", "extremely poor",
    ]


def test_read_latest_raw_picks_the_newest_fetch(tmp_path: Path) -> None:
    for city in config.CITIES:
        (tmp_path / f"{city.lower()}_2026-12-26T070000Z.json").write_bytes(b"old")
        (tmp_path / f"{city.lower()}_2026-12-27T070000Z.json").write_bytes(b"new")

    raw, fetched_at = read_latest_raw(tmp_path)

    assert raw == {city: b"new" for city in config.CITIES}
    assert fetched_at == datetime(2026, 12, 27, 7, tzinfo=timezone.utc)


def test_read_latest_raw_without_files_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="run extract first"):
        read_latest_raw(tmp_path)
