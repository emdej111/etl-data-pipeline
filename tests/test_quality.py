"""
DATA-QUALITY CHECKS.

Simple checks that the data actually arrived and looks sane. This is what
separates a real pipeline from a script — it fails loudly when data is wrong.

PHASE 5 — add these once load works.
Run with:  pytest
"""


def test_row_count():
    """A run should load at least the minimum expected number of rows."""
    # TODO (Phase 5):
    # - query the clean_data table for today's rows
    # - assert count >= config.MIN_EXPECTED_ROWS
    pass


def test_values_in_range():
    """Numeric values should fall within a plausible range."""
    # TODO (Phase 5):
    # - query the value column
    # - assert every value is within your expected min/max
    pass


def test_no_duplicates():
    """The natural key should be unique — proves idempotency works."""
    # TODO (Phase 5):
    # - group by your natural key, assert no group has count > 1
    pass
