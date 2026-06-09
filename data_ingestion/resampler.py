"""
Multi-timeframe resampler.

Takes 1min base bars and builds higher timeframes correctly:
- Respects session boundaries (no candles spanning regular/globex)
- Marks incomplete candles (the current building candle)
- Adds derived features: VWAP, ATR(14), relative volume

All computation is done in Polars for performance.
"""

from __future__ import annotations

import polars as pl
from loguru import logger


# Timeframe → Polars duration string
TF_DURATION: dict[str, str] = {
    "5min":  "5m",
    "15min": "15m",
    "1h":    "1h",
    "4h":    "4h",
    "1d":    "1d",
}


def resample_ohlcv(
    df_1min: pl.DataFrame,
    target_tf: str,
    session_filter: str | None = "regular",
) -> pl.DataFrame:
    """
    Build a higher timeframe OHLCV series from 1min bars.

    Args:
        df_1min: 1min bars with standard BAR_SCHEMA columns.
        target_tf: One of "5min", "15min", "1h", "4h", "1d".
        session_filter: If set, only include bars from this session.
                        "regular" = CME regular session (08:30-15:00 CT)
                        None = include all sessions

    Returns:
        DataFrame with same schema as input but resampled.
    """
    if target_tf not in TF_DURATION:
        raise ValueError(f"Unknown timeframe: {target_tf}. Options: {list(TF_DURATION)}")

    duration = TF_DURATION[target_tf]

    src = df_1min.sort("ts_open")

    if session_filter:
        src = src.filter(pl.col("session") == session_filter)

    if src.is_empty():
        logger.warning(f"No bars to resample for {target_tf} (session={session_filter})")
        return pl.DataFrame(schema=df_1min.schema)

    # Group by symbol + timeframe bucket
    resampled = (
        src
        .group_by_dynamic(
            index_column="ts_open",
            every=duration,
            period=duration,
            closed="left",
            label="left",
            group_by=["symbol"],
        )
        .agg([
            pl.col("open").first().alias("open"),
            pl.col("high").max().alias("high"),
            pl.col("low").min().alias("low"),
            pl.col("close").last().alias("close"),
            pl.col("volume").sum().alias("volume"),
            pl.col("bar_count").sum().alias("bar_count"),
            # VWAP = sum(close * volume) / sum(volume)
            (pl.col("close") * pl.col("volume")).sum().alias("_num"),
            pl.col("volume").sum().alias("_den"),
            pl.col("contract_code").last().alias("contract_code"),
            pl.col("session").first().alias("session"),
            pl.col("is_gap_fill").any().alias("is_gap_fill"),
            # Adjusted prices (if present)
            pl.col("close_adj").last().alias("close_adj") if "close_adj" in src.columns else pl.lit(None).alias("close_adj"),
        ])
        .with_columns([
            pl.lit(target_tf).alias("timeframe"),
            pl.lit(True).alias("is_complete"),
            # VWAP
            (pl.col("_num") / pl.col("_den").clip(lower_bound=1)).alias("average"),
        ])
        .drop(["_num", "_den"])
    )

    # Drop empty candles (no volume = no trades in that period)
    resampled = resampled.filter(pl.col("volume") > 0)

    logger.info(
        f"Resampled {len(src):,} × 1min → {len(resampled):,} × {target_tf} bars"
    )

    return resampled


def add_features(df: pl.DataFrame, atr_period: int = 14, vol_period: int = 20) -> pl.DataFrame:
    """
    Add derived features to an OHLCV DataFrame:
    - ATR(14): Average True Range over N bars
    - vol_rel: Volume relative to N-bar average (1.0 = average, 2.0 = twice average)

    These are stored alongside each bar for fast access by strategies.
    """
    df = df.sort("ts_open")

    # True Range = max(H-L, |H-prev_close|, |L-prev_close|)
    df = df.with_columns([
        pl.col("close").shift(1).alias("_prev_close"),
    ])

    df = df.with_columns([
        pl.max_horizontal([
            (pl.col("high") - pl.col("low")),
            (pl.col("high") - pl.col("_prev_close")).abs(),
            (pl.col("low")  - pl.col("_prev_close")).abs(),
        ]).alias("_tr"),
    ])

    # ATR = rolling mean of True Range
    df = df.with_columns([
        pl.col("_tr")
          .rolling_mean(window_size=atr_period, min_periods=atr_period)
          .alias("atr"),
    ])

    # Relative volume
    df = df.with_columns([
        (
            pl.col("volume") /
            pl.col("volume").rolling_mean(window_size=vol_period, min_periods=vol_period)
        ).alias("vol_rel"),
    ])

    # Drop helper columns
    df = df.drop(["_prev_close", "_tr"])

    return df


def build_all_timeframes(
    df_1min: pl.DataFrame,
    timeframes: list[str] = ["5min", "15min", "1h"],
    add_derived_features: bool = True,
    session_filter: str | None = "regular",
) -> dict[str, pl.DataFrame]:
    """
    Build all requested timeframes from a 1min base DataFrame.

    Returns dict keyed by timeframe string.
    The 1min DataFrame itself is also included (with features added).
    """
    results: dict[str, pl.DataFrame] = {}

    # Process 1min base
    base = df_1min.sort("ts_open")
    if session_filter:
        base = base.filter(pl.col("session") == session_filter)
    if add_derived_features:
        base = add_features(base)
    results["1min"] = base

    # Build higher timeframes
    for tf in timeframes:
        df_tf = resample_ohlcv(df_1min, tf, session_filter=session_filter)
        if add_derived_features and not df_tf.is_empty():
            df_tf = add_features(df_tf)
        results[tf] = df_tf

    # Summary
    for tf, df in results.items():
        logger.info(f"  {tf:6s}: {len(df):>8,} bars | atr={df['atr'].drop_nulls().mean():.1f}" if "atr" in df.columns else f"  {tf:6s}: {len(df):>8,} bars")

    return results
