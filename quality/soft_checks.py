"""
SOFT data-quality checks: something looks unusual, but the data is still loaded.

Every check returns warning texts and never changes the data. "Usual" is what
clean_data already holds, so these checks improve as the table grows.
"""

import os
from dataclasses import dataclass
from datetime import datetime

import pandas as pd
from sqlalchemy import text

from config import config
from load.load_data import get_engine


@dataclass(frozen=True)
class CityHistory:
    """What clean_data holds for one city from before the current fetch."""

    hours: int
    null_share: dict[str, float]
    p99: dict[str, float | None]  # None: the pollutant has no values at all


def window_start(fetched_at: datetime) -> pd.Timestamp:
    """Return the first hour a fetch should contain (local midnight, PAST_DAYS ago)."""
    local = pd.Timestamp(fetched_at).tz_convert(config.API_TIMEZONE)
    start = local.normalize() - pd.DateOffset(days=config.PAST_DAYS)
    return start.tz_convert("UTC")


def read_history(fetched_at: datetime) -> dict[str, CityHistory]:
    """
    Summarise clean_data per city, using only hours before the current fetch.

    Overlapping hours are left out: an earlier run may already have stored the
    same unusual values, and they would then be compared with themselves.
    """
    # Column names come from config, never from input.
    columns = ", ".join(
        f"count({name}) AS {name}_count, "
        f"percentile_cont(0.99) WITHIN GROUP (ORDER BY {name}) AS {name}_p99"
        for name in config.POLLUTANTS
    )
    query = text(
        f"SELECT city, count(*) AS hours, {columns} FROM clean_data "
        "WHERE hour_utc < :start GROUP BY city"
    )
    engine = get_engine()
    try:
        with engine.connect() as connection:
            rows = connection.execute(query, {"start": window_start(fetched_at)}).mappings().all()
    finally:
        engine.dispose()
    return {
        row["city"]: CityHistory(
            hours=row["hours"],
            null_share={n: 1 - row[f"{n}_count"] / row["hours"] for n in config.POLLUTANTS},
            p99={n: row[f"{n}_p99"] for n in config.POLLUTANTS},
        )
        for row in rows
    }


def _check_rows(city: str, rows: pd.DataFrame, fetched_at: datetime) -> list[str]:
    """Compare with the hours this fetch should hold; that depends on the time of day."""
    elapsed = pd.Timestamp(fetched_at) - window_start(fetched_at)
    expected = int(elapsed // pd.Timedelta(hours=1)) + 1
    if len(rows) >= expected * config.SOFT_MIN_ROW_SHARE:
        return []
    return [f"{city}: only {len(rows)} of {expected} expected hours have data"]


def _check_newest(city: str, rows: pd.DataFrame, fetched_at: datetime) -> list[str]:
    newest = rows["hour_utc"].max()
    age = (pd.Timestamp(fetched_at) - newest) / pd.Timedelta(hours=1)
    if age <= config.SOFT_MAX_AGE_HOURS:
        return []
    return [
        f"{city}: newest hour is {newest:%Y-%m-%d %H:%M} UTC, {age:.1f} h before the fetch "
        f"(limit {config.SOFT_MAX_AGE_HOURS} h)"
    ]


def _check_gaps(city: str, rows: pd.DataFrame, past: CityHistory | None) -> list[str]:
    """Per pollutant: one that vanishes completely is only 1/7 of all values."""
    warnings = []
    for name in config.POLLUTANTS:
        share = rows[name].isna().mean()
        usual = past.null_share[name] if past else 0.0
        if share - usual > config.SOFT_MAX_NULL_INCREASE:
            basis = "usually" if past else "too little history, compared with"
            warnings.append(f"{city}: {share:.0%} of {name} values are empty ({basis} {usual:.0%})")
    return warnings


def _check_high(city: str, rows: pd.DataFrame, past: CityHistory | None) -> list[str]:
    """Flag values far above the 99th percentile, which one old outlier cannot move much."""
    warnings = []
    for name in config.POLLUTANTS if past else []:
        if past.p99[name] is None:
            continue
        limit = float(past.p99[name]) * config.SOFT_HIGH_FACTOR
        high = rows.loc[rows[name] > limit]
        if not high.empty:
            top = high.loc[high[name].idxmax()]
            warnings.append(
                f"{city}: {name} is unusually high in {len(high)} h, highest {top[name]:g} at "
                f"{top['hour_utc']:%Y-%m-%d %H:%M} UTC (99% of earlier values are up to "
                f"{past.p99[name]:g})"
            )
    return warnings


def find_warnings(
    df: pd.DataFrame, fetched_at: datetime, history: dict[str, CityHistory]
) -> list[str]:
    """Run all soft checks on the cleaned data and return the warnings."""
    warnings = []
    for city, rows in df.groupby("city"):
        rows = rows.reset_index(drop=True)
        past = history.get(city)
        if past and past.hours < config.SOFT_MIN_HISTORY_HOURS:
            past = None
        warnings += _check_rows(city, rows, fetched_at)
        warnings += _check_newest(city, rows, fetched_at)
        warnings += _check_gaps(city, rows, past)
        warnings += _check_high(city, rows, past)
    return warnings


def cities_without_history(df: pd.DataFrame, history: dict[str, CityHistory]) -> list[str]:
    """Return the cities whose values cannot be compared with the past yet."""
    return [
        city for city in sorted(df["city"].unique())
        if city not in history or history[city].hours < config.SOFT_MIN_HISTORY_HOURS
    ]


def print_warning(message: str) -> None:
    """Print a warning; on GitHub Actions also show it on the run's summary page."""
    prefix = "::warning title=Data quality::" if os.getenv("GITHUB_ACTIONS") else "WARNING: "
    print(f"{prefix}{message}")
