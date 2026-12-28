"""
HARD data-quality checks: the data is broken, so nothing may reach clean_data.

Every check raises DataQualityError naming the city and hour. None of them changes
the data. transform.clean() calls them, so no route into clean_data avoids them.
"""

import json
import unicodedata

import pandas as pd

from config import config

MAX_LISTED = 5  # problems written out in one error message


class DataQualityError(ValueError):
    """The data is invalid and must not be loaded."""


def _fail(problems: list[str]) -> None:
    """Raise one error that lists the first problems and counts the rest."""
    if problems:
        rest = len(problems) - MAX_LISTED
        more = f"; and {rest} more" if rest > 0 else ""
        raise DataQualityError("; ".join(problems[:MAX_LISTED]) + more)


def _hour(value: pd.Timestamp) -> str:
    return f"{value:%Y-%m-%d %H:%M} UTC"


def _normalised(unit: object) -> str:
    """Treat the two Unicode characters for "micro" (U+00B5, U+03BC) as the same."""
    return unicodedata.normalize("NFKC", str(unit))


def check_units(raw: dict[str, bytes]) -> None:
    """Every response must report exactly the units the clean table assumes."""
    problems = []
    for city, body in raw.items():
        units = json.loads(body).get("hourly_units") or {}
        for name, expected in config.EXPECTED_UNITS.items():
            found = units.get(name)
            if _normalised(found) != _normalised(expected):
                problems.append(
                    f"{city}: unit of {name} is {found!r}, expected {expected!r} (all hours)"
                )
    _fail(problems)


def check_keys(df: pd.DataFrame) -> None:
    """
    Every row needs a city and an hour, and a pair may not have contradicting values.

    Exact copies are allowed here: no information is in doubt, so clean() drops them
    and prints a warning.
    """
    problems = []
    for position, row in df.loc[df["city"].isna() | (df["city"] == "")].iterrows():
        hour = "no hour either" if pd.isna(row["hour_utc"]) else _hour(row["hour_utc"])
        problems.append(f"row {position} has no city ({hour})")
    for position, row in df.loc[df["hour_utc"].isna()].iterrows():
        problems.append(f"{row['city']}: row {position} of the response has no hour")
    _fail(problems)

    keys = ["city", "hour_utc"]
    distinct = df.drop_duplicates()
    repeated = distinct.loc[distinct.duplicated(keys), keys].drop_duplicates()
    _fail([f"{city}: contradicting values for {_hour(hour)}" for city, hour in repeated.to_numpy()])


def check_values(df: pd.DataFrame) -> None:
    """No value may be negative or above what is physically possible. Gaps are fine."""
    problems = []
    for name, maximum in config.HARD_MAX.items():
        for _, row in df.loc[(df[name] < 0) | (df[name] > maximum)].iterrows():
            limit = "is negative" if row[name] < 0 else f"is above the limit {maximum}"
            problems.append(f"{row['city']}, {_hour(row['hour_utc'])}: {name} = {row[name]:g} {limit}")
    _fail(problems)
