"""
IB historical data downloader for CME futures.

Downloads OHLCV bars from Interactive Brokers via ib_insync.
Handles:
- Front month resolution (automatic rollover)
- Multiple timeframes (1min, 5min, 15min, 1h)
- Gap detection and logging
- Retry logic with exponential backoff
- Normalization to standard schema

Requirements:
    pip install ib_insync polars loguru

IB TWS or IB Gateway must be running on localhost:7497 (paper)
or localhost:7496 (live) before calling any function here.
"""

from __future__ import annotations

import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

import polars as pl
from loguru import logger

from config.contracts import ContractSpec, get_contract
from config.rollover import contract_code, expiry_date, front_month, rollover_schedule

try:
    from ib_insync import IB, Contract, util
    IB_AVAILABLE = True
except ImportError:
    IB_AVAILABLE = False
    logger.warning("ib_insync not installed. Run: pip install ib_insync")


# ---------------------------------------------------------------------------
# Types
# ---------------------------------------------------------------------------

Timeframe = Literal["1 min", "5 mins", "15 mins", "1 hour", "1 day"]

TIMEFRAME_MAP: dict[str, Timeframe] = {
    "1min":  "1 min",
    "5min":  "5 mins",
    "15min": "15 mins",
    "1h":    "1 hour",
    "1d":    "1 day",
}

# IB bar size → max duration IB allows per request
MAX_DURATION: dict[Timeframe, str] = {
    "1 min":  "1 W",    # 1 week per request
    "5 mins": "1 M",    # 1 month per request
    "15 mins":"1 M",
    "1 hour": "1 Y",    # 1 year per request
    "1 day":  "10 Y",
}

# Output schema — every bar we produce has these exact columns
BAR_SCHEMA = {
    "symbol":        pl.Utf8,
    "timeframe":     pl.Utf8,
    "contract_code": pl.Utf8,
    "ts_open":       pl.Datetime("us", "UTC"),
    "open":          pl.Float64,
    "high":          pl.Float64,
    "low":           pl.Float64,
    "close":         pl.Float64,
    "volume":        pl.Int64,
    "bar_count":     pl.Int32,   # number of trades in the bar (from IB)
    "average":       pl.Float64, # VWAP-like average price from IB
    "is_complete":   pl.Boolean,
    "session":       pl.Utf8,    # "regular" | "globex" | "unknown"
    "is_gap_fill":   pl.Boolean,
}


# ---------------------------------------------------------------------------
# IB connection helper
# ---------------------------------------------------------------------------

class IBConnection:
    """
    Context manager for IB connections.

    Usage:
        with IBConnection() as ib:
            bars = download_contract_bars(ib, ...)
    """

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 7497,   # 7497 = paper trading, 7496 = live
        client_id: int = 1,
        timeout: int = 30,
    ):
        self.host = host
        self.port = port
        self.client_id = client_id
        self.timeout = timeout
        self.ib: IB | None = None

    def __enter__(self) -> IB:
        if not IB_AVAILABLE:
            raise RuntimeError("ib_insync is not installed.")
        self.ib = IB()
        self.ib.connect(
            self.host,
            self.port,
            clientId=self.client_id,
            timeout=self.timeout,
        )
        logger.info(f"Connected to IB at {self.host}:{self.port} (clientId={self.client_id})")
        return self.ib

    def __exit__(self, *_):
        if self.ib and self.ib.isConnected():
            self.ib.disconnect()
            logger.info("Disconnected from IB")


# ---------------------------------------------------------------------------
# Contract resolution
# ---------------------------------------------------------------------------

def build_ib_contract(spec: ContractSpec, year: int, month: int) -> "Contract":
    """Build an IB Contract object for a specific futures expiry."""
    exp_date = expiry_date(year, month)
    # IB expects lastTradeDateOrContractMonth as YYYYMM
    last_trade = f"{year}{month:02d}"

    contract = Contract(
        symbol=spec.ib_symbol,
        secType="FUT",
        exchange=spec.exchange,
        currency=spec.currency,
        lastTradeDateOrContractMonth=last_trade,
    )
    return contract


# ---------------------------------------------------------------------------
# Core download function
# ---------------------------------------------------------------------------

def download_contract_bars(
    ib: "IB",
    spec: ContractSpec,
    year: int,
    month: int,
    start: date,
    end: date,
    timeframe: Timeframe,
    what_to_show: str = "TRADES",
    use_rth: bool = False,   # False = include globex/extended hours
    max_retries: int = 3,
) -> pl.DataFrame:
    """
    Download historical bars for a single contract month from IB.

    Returns a Polars DataFrame with BAR_SCHEMA columns.
    """
    contract = build_ib_contract(spec, year, month)
    code = contract_code(year, month)
    duration = MAX_DURATION[timeframe]

    # IB endDateTime format: "YYYYMMDD HH:MM:SS"
    end_dt_str = end.strftime("%Y%m%d 23:59:59")

    # Calculate duration string from start→end
    days = (end - start).days + 1
    if timeframe in ("1 min", "5 mins", "15 mins"):
        duration_str = f"{min(days, 7)} D"
    elif timeframe in ("1 hour",):
        duration_str = f"{min(days, 365)} D"
    else:
        duration_str = f"{min(days // 365 + 1, 10)} Y"

    logger.info(
        f"Downloading {spec.symbol} {code} {timeframe} "
        f"{start} → {end} (duration={duration_str})"
    )

    for attempt in range(1, max_retries + 1):
        try:
            bars = ib.reqHistoricalData(
                contract,
                endDateTime=end_dt_str,
                durationStr=duration_str,
                barSizeSetting=timeframe,
                whatToShow=what_to_show,
                useRTH=use_rth,
                formatDate=2,  # 2 = UTC unix timestamp
                keepUpToDate=False,
            )

            if not bars:
                logger.warning(f"{spec.symbol} {code}: IB returned 0 bars")
                return pl.DataFrame(schema=BAR_SCHEMA)

            df = _bars_to_dataframe(bars, spec, timeframe, code)
            logger.success(
                f"Downloaded {len(df):,} bars for {spec.symbol} {code} {timeframe}"
            )
            return df

        except Exception as e:
            wait = 2 ** attempt
            logger.warning(
                f"Attempt {attempt}/{max_retries} failed for {spec.symbol} {code}: {e}. "
                f"Retrying in {wait}s..."
            )
            time.sleep(wait)

    logger.error(f"All {max_retries} attempts failed for {spec.symbol} {code}")
    return pl.DataFrame(schema=BAR_SCHEMA)


def _bars_to_dataframe(
    bars: list,
    spec: ContractSpec,
    timeframe: str,
    code: str,
) -> pl.DataFrame:
    """Convert IB bar objects to normalized Polars DataFrame."""

    rows = []
    for bar in bars:
        # IB returns date as unix timestamp (int) when formatDate=2
        ts = datetime.fromtimestamp(bar.date, tz=timezone.utc)

        session = _classify_session(ts)

        rows.append({
            "symbol":        spec.symbol,
            "timeframe":     timeframe,
            "contract_code": code,
            "ts_open":       ts,
            "open":          float(bar.open),
            "high":          float(bar.high),
            "low":           float(bar.low),
            "close":         float(bar.close),
            "volume":        int(bar.volume) if bar.volume >= 0 else 0,
            "bar_count":     int(bar.barCount) if hasattr(bar, "barCount") else 0,
            "average":       float(bar.average) if bar.average > 0 else float(bar.close),
            "is_complete":   True,  # historical bars are always complete
            "session":       session,
            "is_gap_fill":   False,
        })

    df = pl.DataFrame(rows, schema=BAR_SCHEMA)

    # Sort by timestamp, deduplicate
    df = (
        df
        .sort("ts_open")
        .unique(subset=["symbol", "timeframe", "ts_open"], keep="first")
    )

    return df


def _classify_session(ts: datetime) -> str:
    """
    Classify a UTC timestamp into CME session.
    Regular session: 13:30–20:00 UTC (= 08:30–15:00 CT)
    """
    # Convert to CT offset (UTC-6 standard, UTC-5 daylight)
    # Simplified: use hour in UTC
    hour_utc = ts.hour
    minute_utc = ts.minute

    # Regular session: 13:30–20:00 UTC
    regular_start = 13 * 60 + 30  # 13:30 UTC
    regular_end   = 20 * 60        # 20:00 UTC
    current_min   = hour_utc * 60 + minute_utc

    if regular_start <= current_min < regular_end:
        return "regular"
    return "globex"


# ---------------------------------------------------------------------------
# Multi-contract historical download (handles rollovers automatically)
# ---------------------------------------------------------------------------

def download_continuous_history(
    symbol: str,
    start: date,
    end: date,
    timeframes: list[str] = ["1min", "5min", "15min", "1h"],
    ib_port: int = 7497,
    output_dir: Path = Path("data/raw"),
) -> dict[str, pl.DataFrame]:
    """
    Download continuous history across all rollover periods.

    For each contract month that was active between start and end,
    downloads data for that specific contract. This avoids the
    artificial price gaps that appear when using a "continuous" contract.

    Returns dict keyed by timeframe, each value is the full DataFrame
    covering the entire date range.
    """
    spec = get_contract(symbol)
    schedule = rollover_schedule(start, end, spec.rollover_offset_days)
    output_dir.mkdir(parents=True, exist_ok=True)

    results: dict[str, list[pl.DataFrame]] = {tf: [] for tf in timeframes}

    logger.info(
        f"Starting continuous history download for {symbol}: "
        f"{start} → {end}, {len(schedule)} contract periods"
    )

    with IBConnection(port=ib_port) as ib:
        for i, period in enumerate(schedule):
            code = period["contract"]
            roll_date = period["rollover_date"]
            exp_date_val = period["expiry_date"]

            # Determine date range for this contract
            period_start = start if i == 0 else schedule[i - 1]["rollover_date"] + timedelta(days=1)
            period_end   = min(roll_date - timedelta(days=1), end)

            if period_start > period_end:
                continue

            # Parse year/month from code (e.g. "H25" → 3, 2025)
            month_letter = code[0]
            year = 2000 + int(code[1:])
            letter_to_month = {"H": 3, "M": 6, "U": 9, "Z": 12}
            month = letter_to_month[month_letter]

            logger.info(
                f"  [{i+1}/{len(schedule)}] Contract {code}: "
                f"{period_start} → {period_end}"
            )

            for tf_key in timeframes:
                tf_ib = TIMEFRAME_MAP[tf_key]

                # IB has per-request date range limits — chunk if needed
                chunks = _date_chunks(period_start, period_end, tf_ib)

                for chunk_start, chunk_end in chunks:
                    df = download_contract_bars(
                        ib, spec, year, month,
                        start=chunk_start,
                        end=chunk_end,
                        timeframe=tf_ib,
                    )
                    if not df.is_empty():
                        results[tf_key].append(df)

                    # IB rate limiting: max ~60 requests/10min
                    time.sleep(0.5)

    # Combine chunks per timeframe, sort, deduplicate
    final: dict[str, pl.DataFrame] = {}
    for tf_key, frames in results.items():
        if frames:
            combined = pl.concat(frames).sort("ts_open").unique(
                subset=["symbol", "timeframe", "ts_open"], keep="first"
            )
            final[tf_key] = combined

            # Save to Parquet
            out_path = output_dir / f"{symbol}_{tf_key}.parquet"
            combined.write_parquet(out_path)
            logger.success(
                f"Saved {len(combined):,} bars → {out_path}"
            )

    return final


def _date_chunks(
    start: date,
    end: date,
    timeframe: Timeframe,
    chunk_days: int | None = None,
) -> list[tuple[date, date]]:
    """Split a date range into chunks respecting IB's per-request limits."""
    if chunk_days is None:
        limits = {
            "1 min": 5,
            "5 mins": 30,
            "15 mins": 30,
            "1 hour": 365,
            "1 day": 3650,
        }
        chunk_days = limits.get(timeframe, 7)

    chunks = []
    current = start
    while current <= end:
        chunk_end = min(current + timedelta(days=chunk_days - 1), end)
        chunks.append((current, chunk_end))
        current = chunk_end + timedelta(days=1)

    return chunks


# ---------------------------------------------------------------------------
# Gap detection
# ---------------------------------------------------------------------------

def detect_gaps(df: pl.DataFrame, timeframe: str) -> pl.DataFrame:
    """
    Detect missing bars in a OHLCV series.

    Returns DataFrame with gap start/end timestamps and gap duration.
    Only flags gaps within the same session (regular or globex).
    Cross-session gaps are expected and not flagged.
    """
    tf_minutes = {
        "1 min": 1, "5 mins": 5, "15 mins": 15, "1 hour": 60, "1 day": 1440
    }
    expected_gap_minutes = tf_minutes.get(timeframe, 1)

    regular_df = df.filter(pl.col("session") == "regular").sort("ts_open")

    gaps = []
    timestamps = regular_df["ts_open"].to_list()

    for i in range(1, len(timestamps)):
        prev = timestamps[i - 1]
        curr = timestamps[i]
        diff_minutes = (curr - prev).total_seconds() / 60

        if diff_minutes > expected_gap_minutes * 1.5:  # 50% tolerance
            gaps.append({
                "gap_start": prev,
                "gap_end":   curr,
                "gap_minutes": int(diff_minutes),
                "expected_minutes": expected_gap_minutes,
                "missing_bars": int(diff_minutes / expected_gap_minutes) - 1,
            })

    if not gaps:
        return pl.DataFrame(schema={
            "gap_start":       pl.Datetime("us", "UTC"),
            "gap_end":         pl.Datetime("us", "UTC"),
            "gap_minutes":     pl.Int64,
            "expected_minutes":pl.Int64,
            "missing_bars":    pl.Int64,
        })

    return pl.DataFrame(gaps)


# ---------------------------------------------------------------------------
# Quick validation report
# ---------------------------------------------------------------------------

def validate_download(dfs: dict[str, pl.DataFrame]) -> None:
    """Print a quick validation summary after downloading."""
    print("\n" + "=" * 55)
    print("DOWNLOAD VALIDATION SUMMARY")
    print("=" * 55)

    for tf, df in dfs.items():
        if df.is_empty():
            print(f"  {tf:8s} → NO DATA")
            continue

        ts = df["ts_open"]
        gaps = detect_gaps(df, TIMEFRAME_MAP.get(tf, tf))
        regular_pct = (df["session"] == "regular").sum() / len(df) * 100

        print(f"\n  {tf}")
        print(f"    Bars:         {len(df):>10,}")
        print(f"    From:         {ts.min()}")
        print(f"    To:           {ts.max()}")
        print(f"    Regular sess: {regular_pct:.1f}%")
        print(f"    Gaps found:   {len(gaps)}")
        if len(gaps) > 0:
            print(f"    Largest gap:  {gaps['gap_minutes'].max()} min")

    print("=" * 55 + "\n")
