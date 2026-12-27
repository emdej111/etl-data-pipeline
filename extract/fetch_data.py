"""
EXTRACT step.

Pulls raw air quality data from the Open-Meteo API, one request per city, and
saves every response untouched (as JSON) into data/raw/. Keep this step "dumb":
just fetch and store. Cleaning happens later, in transform/.

Run on its own from the project root with:  python -m extract.fetch_data
"""

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

from config import config


# Failures that may pass by themselves. Anything else is raised immediately.
RETRYABLE_ERRORS = (
    requests.ConnectionError,
    requests.Timeout,
    requests.exceptions.ChunkedEncodingError,
)


class ExtractError(RuntimeError):
    """Fetching a city failed. The message names the city and the reason."""


def _check_response(city: str, body: bytes) -> None:
    """Raise ExtractError unless the body holds hourly data for every pollutant."""
    try:
        payload = json.loads(body)
    except ValueError as exc:
        raise ExtractError(f"{city}: response is empty or not valid JSON ({exc})") from exc

    hourly = payload.get("hourly") if isinstance(payload, dict) else None
    if not isinstance(hourly, dict) or not hourly.get("time"):
        raise ExtractError(f"{city}: response contains no hourly data")

    missing = [name for name in config.POLLUTANTS if not hourly.get(name)]
    if missing:
        raise ExtractError(f"{city}: response has no values for {', '.join(missing)}")

    # Single gaps are normal and left for transform; nothing but gaps is not data.
    if all(value is None for name in config.POLLUTANTS for value in hourly[name]):
        raise ExtractError(f"{city}: every value in the response is null")


def _is_retryable_status(status: int) -> bool:
    """Return True for rate limiting and server errors, not for our own mistakes."""
    return status == 429 or status >= 500


def _get_with_retry(city: str, params: dict[str, object]) -> requests.Response:
    """
    Request one city, retrying temporary failures with a growing wait.

    Raises ExtractError with the last reason once every attempt has failed.
    """
    for attempt in range(1, config.API_MAX_ATTEMPTS + 1):
        try:
            response = requests.get(
                config.API_BASE_URL, params=params, timeout=config.API_TIMEOUT_SECONDS
            )
        except RETRYABLE_ERRORS as exc:
            reason, cause = f"request failed ({exc})", exc
        except requests.RequestException as exc:
            raise ExtractError(f"{city}: request failed ({exc})") from exc
        else:
            if response.status_code == 200:
                return response
            # Open-Meteo explains errors in the body, so include it in the message.
            reason, cause = f"HTTP {response.status_code} - {response.text[:500]}", None
            if not _is_retryable_status(response.status_code):
                raise ExtractError(f"{city}: {reason}")

        if attempt < config.API_MAX_ATTEMPTS:
            wait = config.API_RETRY_WAIT_SECONDS * 2 ** (attempt - 1)
            print(f"{city}: attempt {attempt} failed, retrying in {wait} s: {reason}")
            time.sleep(wait)

    raise ExtractError(f"{city}: {reason} [gave up after {attempt} attempts]") from cause


def _fetch_city(city: str, latitude: float, longitude: float) -> bytes:
    """Fetch one city and return the response body exactly as received."""
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": ",".join(config.POLLUTANTS),
        "past_days": config.PAST_DAYS,
        "forecast_days": config.FORECAST_DAYS,
        "timezone": config.API_TIMEZONE,
    }
    response = _get_with_retry(city, params)
    _check_response(city, response.content)
    return response.content


def fetch_raw() -> dict[str, bytes]:
    """
    Fetch all configured cities and return {city: raw response body}.

    All or nothing: the first failing city raises ExtractError, so a partial
    result never reaches save_raw().
    """
    return {
        city: _fetch_city(city, latitude, longitude)
        for city, (latitude, longitude) in config.CITIES.items()
    }


def save_raw(
    data: dict[str, bytes],
    directory: Path | None = None,
    fetched_at: datetime | None = None,
) -> list[Path]:
    """
    Write each response unchanged to <directory>/<city>_<fetched_at, default now>.json.

    Bytes are written as received rather than re-serialised, so the raw layer is
    an exact copy. All files of one run share a timestamp. Mode "xb" refuses to
    overwrite an earlier fetch.
    """
    directory = directory or config.RAW_DATA_DIR
    directory.mkdir(parents=True, exist_ok=True)
    stamp = (fetched_at or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H%M%SZ")

    paths = []
    for city, body in data.items():
        path = directory / f"{city.lower()}_{stamp}.json"
        with path.open("xb") as file:
            file.write(body)
        paths.append(path)
    return paths


if __name__ == "__main__":
    for saved_path in save_raw(fetch_raw()):
        print(f"Saved {saved_path}")
