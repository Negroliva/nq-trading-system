"""
Tests for storage/timescale.py — pure logic, no live DB required.

Tests that DO need a real TimescaleDB are skipped unless TIMESCALE_TEST_URL
is set in the environment.

Run: python -m pytest tests/test_timescale.py -v
"""

import os
from datetime import datetime, timezone

import polars as pl
import pytest

import sys
sys.path.insert(0, str(__file__).replace("\\tests\\test_timescale.py", "").replace("/tests/test_timescale.py", ""))

from storage.timescale import _COLUMNS, _row_tuple

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_bars(n: int = 5) -> pl.DataFrame:
    """Minimal synthetic bars that satisfy the full schema."""
    base = datetime(2025, 3, 17, 13, 30, tzinfo=timezone.utc)
    rows = []
    price = 20_000.0
    for i in range(n):
        ts = base.replace(minute=base.minute + i)
        rows.append({
            "ts_open":       ts,
            "symbol":        "NQ",
            "timeframe":     "1 min",
            "contract_code": "H25",
            "open":          price,
            "high":          price + 5.0,
            "low":           price - 5.0,
            "close":         price + 2.5,
            "volume":        500 + i * 10,
            "bar_count":     50,
            "average":       price + 1.0,
            "is_complete":   True,
            "session":       "regular",
            "is_gap_fill":   False,
            "open_adj":      price,
            "high_adj":      price + 5.0,
            "low_adj":       price - 5.0,
            "close_adj":     price + 2.5,
            "adj_factor":    0.0,
            "atr":           10.0,
            "vol_rel":       1.0,
        })
        price += 2.5
    return pl.from_dicts(rows)


# ---------------------------------------------------------------------------
# Unit tests (no DB)
# ---------------------------------------------------------------------------

class TestRowTuple:
    def test_column_count(self):
        df = _make_bars(1)
        row = df.to_dicts()[0]
        t = _row_tuple(row)
        assert len(t) == len(_COLUMNS)

    def test_column_order(self):
        df = _make_bars(1)
        row = df.to_dicts()[0]
        t = _row_tuple(row)
        # ts_open is first, symbol second
        assert t[0] == row["ts_open"]
        assert t[1] == row["symbol"]

    def test_missing_optional_becomes_none(self):
        df = _make_bars(1)
        row = df.to_dicts()[0]
        row.pop("atr", None)
        row.pop("vol_rel", None)
        t = _row_tuple(row)
        atr_idx = _COLUMNS.index("atr")
        assert t[atr_idx] is None

    def test_all_columns_present(self):
        assert "ts_open" in _COLUMNS
        assert "open_adj" in _COLUMNS
        assert "atr" in _COLUMNS
        assert "vol_rel" in _COLUMNS


class TestMakeBarsSanity:
    def test_schema_columns(self):
        df = _make_bars(10)
        for col in ["symbol", "timeframe", "ts_open", "open", "close", "volume"]:
            assert col in df.columns

    def test_row_count(self):
        assert len(_make_bars(7)) == 7

    def test_prices_ascending(self):
        df = _make_bars(5)
        closes = df["close"].to_list()
        assert closes == sorted(closes)


# ---------------------------------------------------------------------------
# Integration tests (require live TimescaleDB)
# ---------------------------------------------------------------------------

TEST_URL = os.environ.get("TIMESCALE_TEST_URL")
skip_integration = pytest.mark.skipif(
    not TEST_URL,
    reason="Set TIMESCALE_TEST_URL to run integration tests",
)


@skip_integration
class TestIntegration:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from storage.timescale import ensure_schema, delete_bars
        ensure_schema(TEST_URL)
        yield
        # Cleanup after each test
        from datetime import timedelta
        delete_bars(
            "NQ", "1 min",
            datetime(2025, 1, 1, tzinfo=timezone.utc),
            datetime(2026, 1, 1, tzinfo=timezone.utc),
            TEST_URL,
        )

    def test_write_and_read_roundtrip(self):
        from storage.timescale import write_bars, read_bars
        from datetime import timedelta

        df = _make_bars(5)
        written = write_bars(df, TEST_URL)
        assert written == 5

        start = df["ts_open"].min()
        end = df["ts_open"].max() + timedelta(minutes=1)
        result = read_bars("NQ", "1 min", start, end, TEST_URL)
        assert len(result) == 5

    def test_upsert_idempotent(self):
        from storage.timescale import write_bars, read_bars
        from datetime import timedelta

        df = _make_bars(3)
        write_bars(df, TEST_URL)
        write_bars(df, TEST_URL)  # second write should upsert, not duplicate

        start = df["ts_open"].min()
        end = df["ts_open"].max() + timedelta(minutes=1)
        result = read_bars("NQ", "1 min", start, end, TEST_URL)
        assert len(result) == 3

    def test_row_counts(self):
        from storage.timescale import write_bars, row_counts

        write_bars(_make_bars(4), TEST_URL)
        summary = row_counts(TEST_URL)
        nq_row = summary.filter(
            (pl.col("symbol") == "NQ") & (pl.col("timeframe") == "1 min")
        )
        assert nq_row["row_count"][0] == 4

    def test_delete_bars(self):
        from storage.timescale import write_bars, read_bars, delete_bars
        from datetime import timedelta

        df = _make_bars(5)
        write_bars(df, TEST_URL)

        start = df["ts_open"].min()
        end = df["ts_open"].max() + timedelta(minutes=1)
        deleted = delete_bars("NQ", "1 min", start, end, TEST_URL)
        assert deleted == 5

        result = read_bars("NQ", "1 min", start, end, TEST_URL)
        assert len(result) == 0
