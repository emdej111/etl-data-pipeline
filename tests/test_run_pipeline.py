"""Tests for the orchestration. Every step is faked: no API, files or database."""

import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

from pipeline import run_pipeline


@pytest.fixture
def steps(monkeypatch: pytest.MonkeyPatch) -> Mock:
    """Replace all steps with one recorder that keeps their order."""
    recorder = Mock()
    for name in ["fetch_raw", "save_raw", "load_raw", "clean", "read_history", "load"]:
        monkeypatch.setattr(run_pipeline, name, getattr(recorder, name))
    monkeypatch.setattr(run_pipeline, "find_warnings", lambda *_: ["Zagreb: looks odd"])
    monkeypatch.setattr(run_pipeline, "cities_without_history", lambda *_: [])
    return recorder


def names(steps: Mock) -> list[str]:
    return [call[0] for call in steps.method_calls]


def test_steps_run_in_order_with_one_timestamp(steps: Mock) -> None:
    run_pipeline.run()

    assert names(steps) == ["fetch_raw", "save_raw", "load_raw", "clean", "read_history", "load"]
    fetched_at = steps.load_raw.call_args.args[1]
    assert fetched_at.tzinfo is not None
    assert steps.save_raw.call_args.kwargs["fetched_at"] == fetched_at
    assert steps.clean.call_args.args[1] == fetched_at


def test_warning_is_printed_and_the_load_continues(
    steps: Mock, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    run_pipeline.run()
    assert "WARNING: Zagreb: looks odd" in capsys.readouterr().out
    steps.load.assert_called_once()

    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    run_pipeline.run()
    assert "::warning title=Data quality::Zagreb: looks odd" in capsys.readouterr().out


def test_raw_is_stored_before_a_failing_transform(steps: Mock) -> None:
    steps.clean.side_effect = ValueError("bad data")

    with pytest.raises(ValueError, match="bad data"):
        run_pipeline.run()
    assert names(steps) == ["fetch_raw", "save_raw", "load_raw", "clean"]


def test_failure_gives_a_non_zero_exit_code() -> None:
    """What GitHub Actions sees when a step raises."""
    code = (
        "import runpy, extract.fetch_data as f\n"
        "def fail(): raise f.ExtractError('Zagreb: down')\n"
        "f.fetch_raw = fail\n"
        "runpy.run_module('pipeline.run_pipeline', run_name='__main__')\n"
    )
    root = Path(__file__).resolve().parent.parent
    result = subprocess.run(
        [sys.executable, "-c", code], cwd=root, capture_output=True, text=True, timeout=60
    )
    assert result.returncode == 1
    assert "Zagreb: down" in result.stderr
