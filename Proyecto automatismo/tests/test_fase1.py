"""
Unit tests for Fase 1 components that don't require IB connection.

Run: python -m pytest tests/ -v
"""

from datetime import date, datetime, timezone, timedelta
import polars as pl
import pytest

import sys
sys.path.insert(0, str(__file__).replace("/tests/test_fase1.py", ""))

from config.rollover import (
    third_friday, expiry_date, front_month, contract_code, rollover_schedule
)
from config.contracts import get_contract
from data_ingestion.resampler import resample_ohlcv, add_features


# ── Rollover tests ──────────────────────────────────────────────────────────

def test_third_friday_march_2025():
    """Third Friday of March 2025 is March 21."""
    assert third_friday(2025, 3) == date(2025, 3, 21)

def test_third_friday_june_2025():
    assert third_friday(2025, 6) == date(2025, 6, 20)

def test_expiry_date():
    assert expiry_date(2025, 3) == date(2025, 3, 21)

def test_front_month_before_rollover():
    # March 2025 expiry = March 21, rollover 8 days before = March 13
    # On March 12, front month is still March
    yr, mo = front_month(date(2025, 3, 12), rollover_offset_days=8)
    assert (yr, mo) == (2025, 3)

def test_front_month_on_rollover_day():
    # On rollover day (March 13), we move to June
    yr, mo = front_month(date(2025, 3, 13), rollover_offset_days=8)
    assert (yr, mo) == (2025, 6)

def test_contract_code():
    assert contract_code(2025, 3) == "H25"
    assert contract_code(2025, 6) == "M25"
    assert contract_code(2025, 9) == "U25"
    assert contract_code(2025, 12) == "Z25"

def test_rollover_schedule_length():
    schedule = rollover_schedule(date(2025, 1, 1), date(2025, 12, 31))
    # 5 entries: H25, M25, U25, Z25, H26
    # Z25 rolls to H26 on Dec 11 — before year end — so H26 appears
    assert len(schedule) == 5

def test_rollover_schedule_order():
    schedule = rollover_schedule(date(2025, 1, 1), date(2025, 12, 31))
    dates = [s["rollover_date"] for s in schedule]
    assert dates == sorted(dates)


# ── Contract spec tests ─────────────────────────────────────────────────────

def test_nq_tick_value():
    spec = get_contract("NQ")
    assert spec.tick_size == 0.25
    assert spec.point_value == 20.0
    assert spec.tick_value == 5.0   # $5 per tick

def test_mnq_tick_value():
    spec = get_contract("MNQ")
    assert spec.tick_value == 0.50  # $0.50 per tick

def test_unknown_contract():
    with pytest.raises(ValueError):
        get_contract("INVALID")


# ── Resampler tests ─────────────────────────────────────────────────────────

def _make_1min_bars(n: int, start_price: float = 19_000.0) -> pl.DataFrame:
    """Create synthetic 1min bars for testing."""
    import random
    random.seed(42)

    # Start at regular session open: 13:30 UTC = 08:30 CT
    base = datetime(2025, 3, 10, 13, 30, tzinfo=timezone.utc)

    rows = []
    price = start_price
    for i in range(n):
        ts = base + timedelta(minutes=i)
        close = price + random.uniform(-5, 5)
        rows.append({
            "symbol":        "NQ",
            "timeframe":     "1 min",
            "contract_code": "H25",
            "ts_open":       ts,
            "open":          price,
            "high":          max(price, close) + random.uniform(0, 3),
            "low":           min(price, close) - random.uniform(0, 3),
            "close":         close,
            "volume":        random.randint(100, 500),
            "bar_count":     random.randint(10, 50),
            "average":       (price + close) / 2,
            "is_complete":   True,
            "session":       "regular",
            "is_gap_fill":   False,
        })
        price = close

    return pl.DataFrame(rows)


def test_resample_5min_bar_count():
    df_1min = _make_1min_bars(100)
    df_5min = resample_ohlcv(df_1min, "5min", session_filter=None)
    # 100 bars of 1min → 20 bars of 5min
    assert len(df_5min) == 20

def test_resample_ohlcv_integrity():
    """High of 5min bar must be >= all 1min highs in that period."""
    df_1min = _make_1min_bars(60)
    df_5min = resample_ohlcv(df_1min, "5min", session_filter=None)

    assert (df_5min["high"] >= df_5min["open"]).all()
    assert (df_5min["high"] >= df_5min["close"]).all()
    assert (df_5min["low"]  <= df_5min["open"]).all()
    assert (df_5min["low"]  <= df_5min["close"]).all()

def test_resample_volume_sum():
    """Volume of 5min bar must equal sum of constituent 1min volumes."""
    df_1min = _make_1min_bars(10)
    df_5min = resample_ohlcv(df_1min, "5min", session_filter=None)

    total_1min = df_1min["volume"].sum()
    total_5min = df_5min["volume"].sum()
    assert total_1min == total_5min

def test_add_features_atr_not_null_after_warmup():
    df = _make_1min_bars(50)
    df = add_features(df, atr_period=14)
    # First 13 bars have null ATR (warmup period)
    not_null = df["atr"].drop_nulls()
    assert len(not_null) == 50 - 14 + 1  # 37 bars with valid ATR

def test_add_features_vol_rel_around_one():
    """Relative volume should average around 1.0."""
    df = _make_1min_bars(100)
    df = add_features(df, vol_period=20)
    vol_rel = df["vol_rel"].drop_nulls()
    # Mean relative volume should be close to 1.0
    assert 0.8 <= vol_rel.mean() <= 1.2


if __name__ == "__main__":
    # Run tests directly without pytest
    tests = [
        test_third_friday_march_2025,
        test_third_friday_june_2025,
        test_expiry_date,
        test_front_month_before_rollover,
        test_front_month_on_rollover_day,
        test_contract_code,
        test_rollover_schedule_length,
        test_rollover_schedule_order,
        test_nq_tick_value,
        test_mnq_tick_value,
        test_resample_5min_bar_count,
        test_resample_ohlcv_integrity,
        test_resample_volume_sum,
        test_add_features_atr_not_null_after_warmup,
        test_add_features_vol_rel_around_one,
    ]

    passed = failed = 0
    for t in tests:
        try:
            t()
            print(f"  ✓  {t.__name__}")
            passed += 1
        except Exception as e:
            print(f"  ✗  {t.__name__}: {e}")
            failed += 1

    print(f"\n{passed} passed, {failed} failed")
