"""Tests for the extract step. The API is always faked, never called."""

import json
from pathlib import Path
from unittest.mock import Mock

import pytest
import requests

from config import config
from extract import fetch_data
from extract.fetch_data import ExtractError, fetch_raw, save_raw


def make_body(**hourly_overrides: list) -> bytes:
    """Build a response body shaped like a real Open-Meteo answer."""
    hourly = {"time": ["2026-12-25T00:00", "2026-12-25T01:00"]}
    hourly.update({name: [1.5, None] for name in config.POLLUTANTS})
    hourly.update(hourly_overrides)
    # Indentation and a raw "μ" would both change if the body were re-serialised.
    return json.dumps(
        {"hourly_units": {"pm10": "μg/m³"}, "hourly": hourly}, ensure_ascii=False, indent=3
    ).encode()


def make_response(body: bytes, status: int = 200) -> requests.Response:
    """Build a real Response object without any network traffic."""
    response = requests.Response()
    response.status_code = status
    response._content = body
    return response


@pytest.fixture
def fake_get(monkeypatch: pytest.MonkeyPatch) -> Mock:
    """Replace requests.get for every test, so none can reach the real API."""
    fake = Mock(return_value=make_response(make_body()))
    monkeypatch.setattr(fetch_data.requests, "get", fake)
    return fake


@pytest.fixture(autouse=True)
def waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Record the waits between attempts instead of really sleeping."""
    recorded: list[float] = []
    monkeypatch.setattr(fetch_data.time, "sleep", recorded.append)
    return recorded


def test_fetch_makes_one_correct_call_per_city(fake_get: Mock) -> None:
    raw = fetch_raw()

    assert list(raw) == ["Zagreb", "Split", "Rijeka", "Osijek"]
    assert fake_get.call_count == 4
    first_call = fake_get.call_args_list[0]
    assert first_call.args == ("https://air-quality-api.open-meteo.com/v1/air-quality",)
    assert first_call.kwargs["params"] == {
        "latitude": 45.8150,
        "longitude": 15.9819,
        "hourly": "pm10,pm2_5,nitrogen_dioxide,sulphur_dioxide,ozone,"
        "carbon_monoxide,european_aqi",
        "past_days": 2,
        "forecast_days": 1,
        "timezone": "Europe/Zagreb",
    }


def test_saved_files_are_exact_copies(fake_get: Mock, tmp_path: Path) -> None:
    paths = save_raw(fetch_raw(), tmp_path / "raw")

    assert [path.name.split("_")[0] for path in paths] == ["zagreb", "split", "rijeka", "osijek"]
    assert all(path.read_bytes() == make_body() for path in paths)


def test_save_never_overwrites(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fixed_clock = Mock()
    fixed_clock.now.return_value.strftime.return_value = "2026-12-25T000000Z"
    monkeypatch.setattr(fetch_data, "datetime", fixed_clock)
    save_raw({"Zagreb": b"first"}, tmp_path)

    with pytest.raises(FileExistsError):
        save_raw({"Zagreb": b"second"}, tmp_path)
    assert (tmp_path / "zagreb_2026-12-25T000000Z.json").read_bytes() == b"first"


def test_http_error_names_city_and_reason(fake_get: Mock) -> None:
    fake_get.return_value = make_response(b'{"error":true,"reason":"Out of range"}', 400)

    with pytest.raises(ExtractError, match="Zagreb: HTTP 400.*Out of range"):
        fetch_raw()


def test_unreachable_api_names_city_and_reason(fake_get: Mock) -> None:
    fake_get.side_effect = requests.ConnectionError("connection refused")

    with pytest.raises(ExtractError, match="Zagreb: request failed.*connection refused"):
        fetch_raw()


@pytest.mark.parametrize("failure", [
    requests.Timeout("timed out"),
    requests.ConnectionError("connection reset"),
    make_response(b"busy", 503),
    make_response(b"slow down", 429),
])
def test_temporary_failure_is_retried(
    fake_get: Mock, waits: list[float], failure: object
) -> None:
    good = make_response(make_body())
    fake_get.side_effect = [failure, failure, good, good, good, good]

    assert list(fetch_raw()) == list(config.CITIES)
    assert waits == [5, 10]


@pytest.mark.parametrize(("failure", "reason"), [
    (requests.Timeout("timed out"), "timed out"),
    (make_response(b"busy", 503), "HTTP 503 - busy"),
])
def test_last_failed_attempt_is_an_error(
    fake_get: Mock, waits: list[float], failure: object, reason: str
) -> None:
    fake_get.side_effect = [failure] * 4

    with pytest.raises(ExtractError, match=f"Zagreb: .*{reason}.*after 4 attempts"):
        fetch_raw()
    assert fake_get.call_count == 4
    assert waits == [5, 10, 20]


def test_our_own_mistake_is_not_retried(fake_get: Mock, waits: list[float]) -> None:
    fake_get.return_value = make_response(b"bad parameter", 400)

    with pytest.raises(ExtractError, match="HTTP 400"):
        fetch_raw()
    assert fake_get.call_count == 1
    assert waits == []


def test_one_failing_city_fails_the_whole_fetch(fake_get: Mock) -> None:
    good = make_response(make_body())
    fake_get.side_effect = [good, good, good] + [requests.Timeout("timed out")] * 4

    with pytest.raises(ExtractError, match="Osijek: .*timed out"):
        fetch_raw()


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        (b"", "empty or not valid JSON"),
        (b"<html>maintenance</html>", "empty or not valid JSON"),
        (b"{}", "no hourly data"),
        (b"[]", "no hourly data"),
        (make_body(time=[]), "no hourly data"),
        (make_body(ozone=[]), "no values for ozone"),
        (make_body(**{name: [None, None] for name in config.POLLUTANTS}), "is null"),
    ],
)
def test_empty_response_is_an_error(fake_get: Mock, body: bytes, reason: str) -> None:
    fake_get.return_value = make_response(body)

    with pytest.raises(ExtractError, match=f"Zagreb: .*{reason}"):
        fetch_raw()
