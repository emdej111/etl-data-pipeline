"""How data-quality warnings are shown."""

import os


def print_warning(message: str) -> None:
    """Print a warning; on GitHub Actions also show it on the run's summary page."""
    prefix = "::warning title=Data quality::" if os.getenv("GITHUB_ACTIONS") else "WARNING: "
    print(f"{prefix}{message}")
