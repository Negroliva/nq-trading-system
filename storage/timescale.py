"""
TimescaleDB storage for NQ trading pipeline.

Hypertable: market_data
  - Partitioned by ts_open (time dimension)
  - Composite unique key: (symbol, timeframe, ts_open)

Usage:
    conn = "postgresql://user:pass@localhost:5432/trading"
    ensure_schema(conn)
    write_bars(df, conn)
    df = read_bars("NQ", "5min", start, end, conn)
"""

import io
from contextlib import contextmanager
from datetime import datetime
from typing import Optional

import polars as pl
import psycopg2
import psycopg2.extras
from loguru import logger

# ---------------------------------------------------------------------------
# DDL
# ---------------------------------------------------------------------------

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS market_data (
    ts_open         TIMESTAMPTZ     NOT NULL,
    symbol          TEXT            NOT NULL,
    timeframe       TEXT            NOT NULL,
    contract_code   TEXT            NOT NULL,
    open            DOUBLE PRECISION NOT NULL,
    high            DOUBLE PRECISION NOT NULL,
    low             DOUBLE PRECISION NOT NULL,
    close           DOUBLE PRECISION NOT NULL,
    volume          BIGINT          NOT NULL,
    bar_count       INTEGER,
    average         DOUBLE PRECISION,
    is_complete     BOOLEAN         NOT NULL DEFAULT TRUE,
    session         TEXT,
    is_gap_fill     BOOLEAN         NOT NULL DEFAULT FALSE,
    open_adj        DOUBLE PRECISION,
    high_adj        DOUBLE PRECISION,
    low_adj         DOUBLE PRECISION,
    close_adj       DOUBLE PRECISION,
    adj_factor      DOUBLE PRECISION,
    atr             DOUBLE PRECISION,
    vol_rel         DOUBLE PRECISION,
    PRIMARY KEY (ts_open, symbol, timeframe)
);
"""

_CREATE_HYPERTABLE = """
SELECT create_hypertable(
    'market_data',
    'ts_open',
    if_not_exists => TRUE,
    chunk_time_interval => INTERVAL '7 days'
);
"""

_CREATE_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_market_data_symbol_tf ON market_data (symbol, timeframe);",
    "CREATE INDEX IF NOT EXISTS idx_market_data_session ON market_data (session);",
]

# All columns in insertion order (must match _INSERT_SQL and _row_tuple)
_COLUMNS = [
    "ts_open", "symbol", "timeframe", "contract_code",
    "open", "high", "low", "close", "volume", "bar_count", "average",
    "is_complete", "session", "is_gap_fill",
    "open_adj", "high_adj", "low_adj", "close_adj", "adj_factor",
    "atr", "vol_rel",
]

_INSERT_SQL = f"""
INSERT INTO market_data ({', '.join(_COLUMNS)})
VALUES %s
ON CONFLICT (ts_open, symbol, timeframe) DO UPDATE SET
    contract_code = EXCLUDED.contract_code,
    open          = EXCLUDED.open,
    high          = EXCLUDED.high,
    low           = EXCLUDED.low,
    close         = EXCLUDED.close,
    volume        = EXCLUDED.volume,
    bar_count     = EXCLUDED.bar_count,
    average       = EXCLUDED.average,
    is_complete   = EXCLUDED.is_complete,
    session       = EXCLUDED.session,
    is_gap_fill   = EXCLUDED.is_gap_fill,
    open_adj      = EXCLUDED.open_adj,
    high_adj      = EXCLUDED.high_adj,
    low_adj       = EXCLUDED.low_adj,
    close_adj     = EXCLUDED.close_adj,
    adj_factor    = EXCLUDED.adj_factor,
    atr           = EXCLUDED.atr,
    vol_rel       = EXCLUDED.vol_rel;
"""


# ---------------------------------------------------------------------------
# Connection helpers
# ---------------------------------------------------------------------------

@contextmanager
def _connect(conn_str: str):
    conn = psycopg2.connect(conn_str)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Schema management
# ---------------------------------------------------------------------------

def ensure_schema(conn_str: str) -> None:
    """Create market_data hypertable and indexes if they don't exist."""
    with _connect(conn_str) as conn:
        with conn.cursor() as cur:
            cur.execute(_CREATE_TABLE)
            try:
                cur.execute(_CREATE_HYPERTABLE)
                logger.info("TimescaleDB hypertable 'market_data' ready")
            except psycopg2.errors.UndefinedFunction:
                # TimescaleDB extension not installed — plain table still works
                logger.warning(
                    "TimescaleDB extension not found; 'market_data' created as plain table"
                )
                conn.rollback()
                with conn.cursor() as cur2:
                    cur2.execute(_CREATE_TABLE)
            for idx_sql in _CREATE_INDEXES:
                cur.execute(idx_sql)


# ---------------------------------------------------------------------------
# Write
# ---------------------------------------------------------------------------

def _row_tuple(row: dict) -> tuple:
    """Extract values in _COLUMNS order, coercing None for missing optional cols."""
    return tuple(row.get(col) for col in _COLUMNS)


def write_bars(
    df: pl.DataFrame,
    conn_str: str,
    *,
    batch_size: int = 5_000,
) -> int:
    """
    Upsert bars into market_data.

    Args:
        df: Polars DataFrame with BAR_SCHEMA columns (adjusted + features optional).
        conn_str: psycopg2 connection string.
        batch_size: Rows per execute_values call.

    Returns:
        Number of rows written.
    """
    if df.is_empty():
        logger.debug("write_bars: empty DataFrame, nothing to write")
        return 0

    rows = df.to_dicts()
    total = len(rows)

    with _connect(conn_str) as conn:
        with conn.cursor() as cur:
            for i in range(0, total, batch_size):
                batch = [_row_tuple(r) for r in rows[i : i + batch_size]]
                psycopg2.extras.execute_values(cur, _INSERT_SQL, batch, page_size=batch_size)

    logger.info(f"write_bars: upserted {total} rows ({df['symbol'][0]} / {df['timeframe'][0]})")
    return total


def bulk_load(
    df: pl.DataFrame,
    conn_str: str,
) -> int:
    """
    Fast initial load via COPY. No upsert — use only for clean initial imports.

    Returns number of rows loaded.
    """
    if df.is_empty():
        return 0

    # Build CSV in memory
    buf = io.StringIO()
    rows = df.to_dicts()
    for row in rows:
        values = []
        for col in _COLUMNS:
            v = row.get(col)
            if v is None:
                values.append(r"\N")
            elif isinstance(v, bool):
                values.append("t" if v else "f")
            else:
                values.append(str(v))
        buf.write("\t".join(values) + "\n")
    buf.seek(0)

    with _connect(conn_str) as conn:
        with conn.cursor() as cur:
            cur.copy_from(buf, "market_data", columns=_COLUMNS, null=r"\N")

    total = len(rows)
    logger.info(f"bulk_load: loaded {total} rows via COPY")
    return total


# ---------------------------------------------------------------------------
# Read
# ---------------------------------------------------------------------------

def read_bars(
    symbol: str,
    timeframe: str,
    start: datetime,
    end: datetime,
    conn_str: str,
    *,
    session: Optional[str] = None,
    complete_only: bool = True,
) -> pl.DataFrame:
    """
    Read bars from market_data as a Polars DataFrame.

    Args:
        symbol: e.g. "NQ"
        timeframe: e.g. "5min" or "5 mins"
        start: inclusive lower bound (UTC-aware recommended)
        end: exclusive upper bound
        conn_str: psycopg2 connection string
        session: "regular" | "globex" | None (all)
        complete_only: exclude bars where is_complete=False

    Returns:
        Polars DataFrame sorted by ts_open ascending.
    """
    filters = [
        "symbol = %(symbol)s",
        "timeframe = %(timeframe)s",
        "ts_open >= %(start)s",
        "ts_open < %(end)s",
    ]
    params: dict = {"symbol": symbol, "timeframe": timeframe, "start": start, "end": end}

    if session is not None:
        filters.append("session = %(session)s")
        params["session"] = session

    if complete_only:
        filters.append("is_complete = TRUE")

    where = " AND ".join(filters)
    sql = f"SELECT {', '.join(_COLUMNS)} FROM market_data WHERE {where} ORDER BY ts_open;"

    with psycopg2.connect(conn_str) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()

    if not rows:
        return pl.DataFrame(schema={col: pl.Utf8 for col in _COLUMNS})

    return pl.from_records(rows, schema=_COLUMNS, orient="row")


# ---------------------------------------------------------------------------
# Maintenance
# ---------------------------------------------------------------------------

def delete_bars(
    symbol: str,
    timeframe: str,
    start: datetime,
    end: datetime,
    conn_str: str,
) -> int:
    """Delete bars in [start, end) range. Returns count of deleted rows."""
    sql = """
        DELETE FROM market_data
        WHERE symbol = %(symbol)s
          AND timeframe = %(timeframe)s
          AND ts_open >= %(start)s
          AND ts_open < %(end)s;
    """
    with _connect(conn_str) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, {"symbol": symbol, "timeframe": timeframe, "start": start, "end": end})
            count = cur.rowcount

    logger.info(f"delete_bars: removed {count} rows ({symbol} / {timeframe})")
    return count


def row_counts(conn_str: str) -> pl.DataFrame:
    """Return (symbol, timeframe, count, min_ts, max_ts) summary."""
    sql = """
        SELECT
            symbol,
            timeframe,
            COUNT(*)                AS row_count,
            MIN(ts_open)::TEXT      AS min_ts,
            MAX(ts_open)::TEXT      AS max_ts
        FROM market_data
        GROUP BY symbol, timeframe
        ORDER BY symbol, timeframe;
    """
    with psycopg2.connect(conn_str) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()

    return pl.from_records(
        rows,
        schema=["symbol", "timeframe", "row_count", "min_ts", "max_ts"],
        orient="row",
    )
