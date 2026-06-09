"""
Panama Canal price adjustment for continuous futures contracts.

When building a continuous price series across multiple contract months,
the gaps at rollover points create artificial price discontinuities that
break backtesting and ML models.

The Panama Canal method adjusts ALL historical prices backward by the
cumulative rollover gaps, keeping the most recent contract unadjusted.

Example:
    NQ March → June rollover:
    March close: 19,850  |  June open: 19,920  → gap = +70 points
    All bars before this rollover get shifted DOWN by 70 points.

This preserves returns (%) and volatility exactly, while eliminating
the artifact spike in the price series.

Reference: "Kaufman's New Trading Systems and Methods" (2005)
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import polars as pl
from loguru import logger

from config.rollover import rollover_schedule


def adjust_continuous_series(
    df: pl.DataFrame,
    rollover_dates: list[date],
) -> pl.DataFrame:
    """
    Apply Panama Canal backward adjustment to a multi-contract DataFrame.

    Args:
        df: DataFrame with BAR_SCHEMA columns, sorted by ts_open.
            Must include bars from multiple contract months.
        rollover_dates: List of dates when front month changed.
            These come from rollover_schedule().

    Returns:
        DataFrame with an additional column `close_adj` (adjusted close)
        and `adj_factor` (cumulative adjustment applied, in points).
        Original OHLCV columns are preserved unadjusted.
    """
    if df.is_empty():
        return df.with_columns([
            pl.col("close").alias("close_adj"),
            pl.lit(0.0).alias("adj_factor"),
        ])

    df = df.sort("ts_open")

    # We work backwards: the most recent data gets adj_factor = 0
    # Each rollover adds a gap to all prior bars

    # Add date column for filtering
    df = df.with_columns([
        pl.col("ts_open").dt.date().alias("_date"),
        pl.lit(0.0).alias("adj_factor"),
        pl.col("close").alias("close_adj"),
        pl.col("open").alias("open_adj"),
        pl.col("high").alias("high_adj"),
        pl.col("low").alias("low_adj"),
    ])

    # Sort rollover dates descending (most recent first)
    sorted_rollovers = sorted(rollover_dates, reverse=True)

    cumulative_adjustment = 0.0

    for roll_date in sorted_rollovers:
        # Find the last close before rollover and first open on/after rollover
        before = df.filter(pl.col("_date") < roll_date)
        after  = df.filter(pl.col("_date") >= roll_date)

        if before.is_empty() or after.is_empty():
            logger.debug(f"Skipping rollover {roll_date}: insufficient data on one side")
            continue

        last_close_before = before["close_adj"][-1]
        first_open_after  = after["open_adj"][0]

        gap = first_open_after - last_close_before  # positive = premium in new contract

        if abs(gap) < 0.01:
            logger.debug(f"Rollover {roll_date}: gap too small ({gap:.2f}), skipping")
            continue

        cumulative_adjustment -= gap  # subtract gap from all prior bars

        logger.info(
            f"Rollover {roll_date}: gap={gap:+.2f} pts, "
            f"cumulative adj={cumulative_adjustment:.2f} pts"
        )

        # Apply cumulative adjustment to all bars before this rollover
        df = df.with_columns([
            pl.when(pl.col("_date") < roll_date)
              .then(pl.col("open_adj")  + pl.lit(cumulative_adjustment))
              .otherwise(pl.col("open_adj"))
              .alias("open_adj"),

            pl.when(pl.col("_date") < roll_date)
              .then(pl.col("high_adj")  + pl.lit(cumulative_adjustment))
              .otherwise(pl.col("high_adj"))
              .alias("high_adj"),

            pl.when(pl.col("_date") < roll_date)
              .then(pl.col("low_adj")   + pl.lit(cumulative_adjustment))
              .otherwise(pl.col("low_adj"))
              .alias("low_adj"),

            pl.when(pl.col("_date") < roll_date)
              .then(pl.col("close_adj") + pl.lit(cumulative_adjustment))
              .otherwise(pl.col("close_adj"))
              .alias("close_adj"),

            pl.when(pl.col("_date") < roll_date)
              .then(pl.lit(cumulative_adjustment))
              .otherwise(pl.col("adj_factor"))
              .alias("adj_factor"),
        ])

    # Drop helper column
    df = df.drop("_date")

    n_adjusted = (df["adj_factor"] != 0).sum()
    logger.success(
        f"Adjustment complete. {n_adjusted:,} bars adjusted across "
        f"{len(sorted_rollovers)} rollover points."
    )

    return df


def build_adjusted_series(
    symbol: str,
    raw_dir: Path = Path("data/raw"),
    adj_dir: Path = Path("data/adjusted"),
    timeframes: list[str] = ["1min", "5min", "15min", "1h"],
    start: date | None = None,
    end: date | None = None,
) -> dict[str, pl.DataFrame]:
    """
    Load raw parquet files and produce Panama-adjusted continuous series.

    Reads from data/raw/{symbol}_{tf}.parquet
    Writes to data/adjusted/{symbol}_{tf}_adj.parquet
    """
    from config.contracts import get_contract

    spec = get_contract(symbol)
    adj_dir.mkdir(parents=True, exist_ok=True)

    results = {}

    for tf in timeframes:
        raw_path = raw_dir / f"{symbol}_{tf}.parquet"
        if not raw_path.exists():
            logger.warning(f"Raw file not found: {raw_path}")
            continue

        df = pl.read_parquet(raw_path)

        if start:
            df = df.filter(pl.col("ts_open").dt.date() >= start)
        if end:
            df = df.filter(pl.col("ts_open").dt.date() <= end)

        if df.is_empty():
            logger.warning(f"No data for {symbol} {tf} in range")
            continue

        actual_start = df["ts_open"].min().date()
        actual_end   = df["ts_open"].max().date()

        # Get rollover dates within our data range
        schedule = rollover_schedule(actual_start, actual_end, spec.rollover_offset_days)
        rollover_dates = [s["rollover_date"] for s in schedule]

        logger.info(f"Adjusting {symbol} {tf}: {len(rollover_dates)} rollover points")

        df_adj = adjust_continuous_series(df, rollover_dates)

        out_path = adj_dir / f"{symbol}_{tf}_adj.parquet"
        df_adj.write_parquet(out_path)
        logger.success(f"Saved adjusted series → {out_path} ({len(df_adj):,} bars)")

        results[tf] = df_adj

    return results
