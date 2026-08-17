"""
Fase 1 — Data pipeline entry point.

Run this script to:
1. Download historical NQ bars from IB (all contract months)
2. Apply Panama Canal price adjustment
3. Build multi-timeframe series (1min, 5min, 15min, 1h)
4. Validate and print summary

Usage:
    python run_pipeline.py --symbol NQ --years 3 --port 7497

Requirements:
    - IB TWS or IB Gateway running on the configured port
    - pip install ib_insync polars loguru

Output:
    data/raw/NQ_*.parquet       Raw bars per contract month
    data/adjusted/NQ_*_adj.parquet   Panama-adjusted continuous series
    data/final/NQ_*.parquet     Multi-timeframe, feature-enriched, ready for backtest
"""

import argparse
from datetime import date, timedelta
from pathlib import Path

from loguru import logger

from data_ingestion.ib_downloader import (
    download_continuous_history,
    validate_download,
)
from data_ingestion.price_adjustment import build_adjusted_series
from data_ingestion.resampler import build_all_timeframes


def parse_args():
    p = argparse.ArgumentParser(description="NQ data pipeline - Fase 1")
    p.add_argument("--symbol", default="NQ", help="Futures symbol (NQ, MNQ, ES)")
    p.add_argument("--years",  type=int, default=3,    help="Years of history to download")
    p.add_argument("--port",   type=int, default=7497,  help="IB port (7497=paper, 7496=live)")
    p.add_argument("--skip-download", action="store_true", help="Skip IB download, use existing raw files")
    return p.parse_args()


def main():
    args = parse_args()

    end   = date.today() - timedelta(days=1)  # yesterday
    start = date(end.year - args.years, end.month, end.day)

    logger.info(f"=== NQ Trading System — Data Pipeline ===")
    logger.info(f"Symbol:  {args.symbol}")
    logger.info(f"Range:   {start} → {end}")
    logger.info(f"IB Port: {args.port}")

    raw_dir  = Path("data/raw")
    adj_dir  = Path("data/adjusted")
    fin_dir  = Path("data/final")
    fin_dir.mkdir(parents=True, exist_ok=True)

    timeframes = ["1min", "5min", "15min", "1h"]

    # ── Step 1: Download ────────────────────────────────────────────────────
    if not args.skip_download:
        logger.info("\n── Step 1: Downloading from IB ──")
        raw_dfs = download_continuous_history(
            symbol=args.symbol,
            start=start,
            end=end,
            timeframes=timeframes,
            ib_port=args.port,
            output_dir=raw_dir,
        )
        validate_download(raw_dfs)
    else:
        logger.info("\n── Step 1: Skipped (--skip-download) ──")

    # ── Step 2: Price adjustment ────────────────────────────────────────────
    logger.info("\n── Step 2: Panama Canal price adjustment ──")
    adj_dfs = build_adjusted_series(
        symbol=args.symbol,
        raw_dir=raw_dir,
        adj_dir=adj_dir,
        timeframes=timeframes,
        start=start,
        end=end,
    )

    # ── Step 3: Build all timeframes + features ─────────────────────────────
    logger.info("\n── Step 3: Building multi-timeframe series ──")

    if "1min" in adj_dfs:
        final_dfs = build_all_timeframes(
            df_1min=adj_dfs["1min"],
            timeframes=["5min", "15min", "1h"],
            add_derived_features=True,
            session_filter="regular",
        )

        for tf, df in final_dfs.items():
            out = fin_dir / f"{args.symbol}_{tf}_final.parquet"
            df.write_parquet(out)
            logger.success(f"Final: {out} ({len(df):,} bars)")

    logger.info("\n=== Pipeline complete ===")
    logger.info(f"Data ready in: {fin_dir.resolve()}")
    logger.info("Next step: implement backtesting engine (Fase 1 - Step 2)")


if __name__ == "__main__":
    main()
