"""Tests for the hard and soft data-quality checks."""

import json
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest
from sqlalchemy import text

from config import config
from load.load_data import get_engine, load
from pipeline import run_pipeline
from quality.hard_checks import DataQualityError, check_keys
from quality.soft_checks import (
    CityHistory,
    cities_without_history,
    find_warnings,
    read_history,
    window_start,
)
from transform.clean_data import clean

# 06:17 in Zagreb: 2 past days + hours 00-06 of today = 55 hours
FETCHED_AT = datetime(2026, 12, 28, 5, 17, tzinfo=timezone.utc)
EXPECTED_HOURS = 55


def make_body(units: dict | None = None, **overrides: list) -> bytes:
    """Build a response for two hours, 23:00 and 00:00 UTC; every value is 10."""
    hourly = {"time": ["2026-12-27T00:00", "2026-12-27T01:00"]}
    hourly.update({name: [10, 10] for name in config.POLLUTANTS})
    return json.dumps({
        "utc_offset_seconds": 3600,
        "hourly_units": {**config.EXPECTED_UNITS, **(units or {})},
        "hourly": {**hourly, **overrides},
    }).encode()


# --- Hard checks ---

@pytest.mark.parametrize("name", config.POLLUTANTS)
def test_negative_value_names_city_and_hour(name: str) -> None:
    raw = {"Zagreb": make_body(), "Split": make_body(**{name: [10, -0.1]})}
    with pytest.raises(
        DataQualityError, match=f"Split, 2026-12-27 00:00 UTC: {name} = -0.1 is negative"
    ):
        clean(raw, FETCHED_AT)


@pytest.mark.parametrize(("name", "maximum"), config.HARD_MAX.items())
def test_only_values_above_the_limit_fail(name: str, maximum: int) -> None:
    assert len(clean({"Zagreb": make_body(**{name: [0, maximum]})}, FETCHED_AT)) == 2

    with pytest.raises(
        DataQualityError, match=f"Zagreb, 2026-12-26 23:00 UTC: {name} = .* above the limit"
    ):
        clean({"Zagreb": make_body(**{name: [maximum + 1, 10]})}, FETCHED_AT)


def test_every_pollutant_has_a_limit_and_a_unit() -> None:
    assert set(config.HARD_MAX) == set(config.POLLUTANTS)
    assert set(config.EXPECTED_UNITS) == {"time", *config.POLLUTANTS}


@pytest.mark.parametrize(("name", "unit"), [
    ("carbon_monoxide", "mg/m³"), ("european_aqi", "USAQI"), ("time", "unixtime"), ("ozone", None),
])
def test_changed_unit_is_an_error(name: str, unit: str | None) -> None:
    with pytest.raises(DataQualityError, match=f"Split: unit of {name} is {unit!r}, expected"):
        clean({"Zagreb": make_body(), "Split": make_body({name: unit})}, FETCHED_AT)


def test_missing_units_are_an_error() -> None:
    payload = json.loads(make_body())
    del payload["hourly_units"]
    with pytest.raises(DataQualityError, match="Zagreb: unit of time is None"):
        clean({"Zagreb": json.dumps(payload).encode()}, FETCHED_AT)


def test_other_micro_character_is_the_same_unit() -> None:
    assert len(clean({"Zagreb": make_body({"pm10": "\u00b5g/m³"})}, FETCHED_AT)) == 2


def test_row_without_hour_is_an_error() -> None:
    body = make_body(time=["2026-12-27T00:00", None])
    with pytest.raises(DataQualityError, match="Zagreb: row 1 of the response has no hour"):
        clean({"Zagreb": body}, FETCHED_AT)


@pytest.mark.parametrize("city", [None, ""])
def test_row_without_city_is_an_error(city: str | None) -> None:
    df = pd.DataFrame({"city": ["Zagreb", city], "hour_utc": pd.Timestamp("2026-12-27", tz="UTC")})
    with pytest.raises(DataQualityError, match="row 1 has no city .2026-12-27 00:00 UTC"):
        check_keys(df)


@pytest.mark.parametrize("values", [[10, 20], [10, None]])
def test_contradicting_duplicates_are_an_error(values: list[int | None]) -> None:
    body = make_body(time=["2026-12-27T00:00"] * 2, pm10=values)
    with pytest.raises(
        DataQualityError, match="Zagreb: contradicting values for 2026-12-26 23:00 UTC"
    ):
        clean({"Zagreb": body}, FETCHED_AT)


def test_long_error_is_shortened() -> None:
    bad = {name: [-1, -1] for name in config.POLLUTANTS}
    with pytest.raises(DataQualityError, match="and 9 more$"):
        clean({"Zagreb": make_body(**bad)}, FETCHED_AT)


def test_hard_failure_keeps_raw_but_leaves_clean_data_untouched(
    postgres_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw = {"Zagreb": make_body(), "Split": make_body(ozone=[10, -5])}
    monkeypatch.setattr(config, "DATABASE_URL", postgres_url)
    monkeypatch.setattr(run_pipeline, "fetch_raw", lambda: raw)
    monkeypatch.setattr(run_pipeline, "save_raw", lambda *_, **__: [])
    engine = get_engine()
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS clean_data, raw_data"))

    with pytest.raises(DataQualityError, match="Split, .*ozone = -5"):
        run_pipeline.run()

    with engine.connect() as connection:
        stored = connection.execute(text("SELECT payload::text FROM raw_data ORDER BY id"))
        assert [body.encode() for body in stored.scalars()] == list(raw.values())
        assert connection.execute(text("SELECT count(*) FROM clean_data")).scalar_one() == 0
    engine.dispose()


# --- Dropped rows are always reported ---

def test_exact_duplicates_are_dropped_with_a_count(capsys: pytest.CaptureFixture[str]) -> None:
    # A gap (None) in both copies must still count as equal.
    copies = make_body(time=["2026-12-27T00:00"] * 2, ozone=[None, None])
    df = clean({"Zagreb": make_body(), "Split": copies}, FETCHED_AT)

    assert list(df["city"]) == ["Split", "Zagreb", "Zagreb"]
    out = capsys.readouterr().out
    assert "Split: 1 exact duplicate row(s) dropped" in out
    assert "Zagreb" not in out


def test_empty_hours_are_dropped_with_a_count(capsys: pytest.CaptureFixture[str]) -> None:
    one_empty = make_body(**{name: [10, None] for name in config.POLLUTANTS})
    df = clean({"Zagreb": make_body(), "Split": one_empty}, FETCHED_AT)

    assert list(df["city"]) == ["Split", "Zagreb", "Zagreb"]
    out = capsys.readouterr().out
    assert "Split: 1 hour(s) without any value dropped" in out
    assert "Zagreb" not in out


def test_nothing_is_printed_when_nothing_is_dropped(capsys: pytest.CaptureFixture[str]) -> None:
    clean({"Zagreb": make_body()}, FETCHED_AT)
    assert capsys.readouterr().out == ""


# --- Soft checks ---

def make_rows(hours: int = EXPECTED_HOURS, **overrides: object) -> pd.DataFrame:
    """Build cleaned rows for Zagreb, ending with the hour of the fetch."""
    end = pd.Timestamp(FETCHED_AT).floor("h")
    df = pd.DataFrame({
        "city": "Zagreb",
        "hour_utc": pd.date_range(end=end, periods=hours, freq="h"),
        "local_date": end.date(),
        **{name: 10.0 for name in config.POLLUTANTS},
        "aqi_category": "good",
    })
    return df.assign(**overrides)


def make_history(hours: int = 1000, null_share: float = 0.0) -> dict[str, CityHistory]:
    return {"Zagreb": CityHistory(
        hours, dict.fromkeys(config.POLLUTANTS, null_share), dict.fromkeys(config.POLLUTANTS, 10.0)
    )}


def with_gaps(share: float) -> pd.DataFrame:
    df = make_rows()
    df.loc[: round(len(df) * share) - 1, "ozone"] = float("nan")
    return df


def test_normal_data_gives_no_warning() -> None:
    assert find_warnings(make_rows(), FETCHED_AT, make_history()) == []


@pytest.mark.parametrize(("fetched_at", "start"), [
    ("2026-12-28T05:17", "2026-12-25T23:00"),
    ("2026-12-27T23:53", "2026-12-25T23:00"),  # already the 28th in Zagreb
    ("2027-03-29T05:17", "2027-03-26T23:00"),  # across the start of summer time
])
def test_window_starts_at_local_midnight(fetched_at: str, start: str) -> None:
    fetched = datetime.fromisoformat(fetched_at).replace(tzinfo=timezone.utc)
    assert window_start(fetched) == pd.Timestamp(start, tz="UTC")


def test_fewer_rows_is_a_warning() -> None:
    assert find_warnings(make_rows(50), FETCHED_AT, {}) == []
    assert find_warnings(make_rows(40), FETCHED_AT, {}) == [
        "Zagreb: only 40 of 55 expected hours have data"
    ]


def test_old_newest_hour_is_a_warning() -> None:
    late = FETCHED_AT + timedelta(hours=3)
    [warning] = find_warnings(make_rows(58), late, {})
    assert warning.startswith("Zagreb: newest hour is 2026-12-28 05:00 UTC, 3.3 h before")


def test_more_gaps_than_usual_is_a_warning() -> None:
    assert find_warnings(with_gaps(0.05), FETCHED_AT, make_history()) == []
    [warning] = find_warnings(with_gaps(0.4), FETCHED_AT, make_history())
    assert warning == "Zagreb: 40% of ozone values are empty (usually 0%)"
    # The same share is not news where it is usual.
    assert find_warnings(with_gaps(0.4), FETCHED_AT, make_history(null_share=0.35)) == []


def test_gaps_are_checked_without_history_too() -> None:
    [warning] = find_warnings(with_gaps(0.4), FETCHED_AT, {})
    assert "too little history" in warning


def test_unusually_high_value_is_a_warning() -> None:
    df = make_rows()
    df.loc[54, "pm10"] = 20.0
    assert find_warnings(df, FETCHED_AT, make_history()) == []
    df.loc[54, "pm10"] = 20.5
    [warning] = find_warnings(df, FETCHED_AT, make_history())
    assert "pm10 is unusually high in 1 h, highest 20.5 at 2026-12-28 05:00 UTC" in warning


def test_short_history_is_not_used_and_is_reported() -> None:
    df, short = make_rows(pm10=500.0), make_history(hours=167)
    assert find_warnings(df, FETCHED_AT, short) == []
    assert cities_without_history(df, short) == ["Zagreb"]
    assert cities_without_history(df, {}) == ["Zagreb"]
    assert cities_without_history(df, make_history(hours=168)) == []


def test_soft_checks_do_not_change_the_data() -> None:
    df = with_gaps(0.4).assign(pm10=500.0)
    before = df.copy()
    assert find_warnings(df, FETCHED_AT, make_history())
    pd.testing.assert_frame_equal(df, before)


def test_history_ignores_hours_of_the_current_fetch(
    postgres_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "DATABASE_URL", postgres_url)
    engine = get_engine()
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS clean_data, raw_data"))
    engine.dispose()

    df = make_rows(EXPECTED_HOURS + 200)
    df.loc[200:, "pm10"] = 900.0  # inside the current fetch, so not history
    df.loc[:49, "ozone"] = float("nan")
    df["sulphur_dioxide"] = float("nan")
    load(df)

    history = read_history(FETCHED_AT)["Zagreb"]
    assert history.hours == 200
    assert history.p99["pm10"] == 10
    assert history.null_share["ozone"] == 0.25
    assert history.p99["sulphur_dioxide"] is None
