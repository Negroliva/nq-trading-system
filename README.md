# NQ Trading System — Fase 1: Fundamentos de datos

Sistema integral de trading para futuros NQ (E-mini Nasdaq-100) en cuentas de fondeo Apex Trader Funding.

## Estructura del proyecto

```
nq_trading_system/
├── config/
│   ├── contracts.py       Especificaciones de contratos (tick size, point value, márgenes)
│   └── rollover.py        Calendario de vencimientos y fechas de rollover CME
│
├── data_ingestion/
│   ├── ib_downloader.py   Descarga históricos desde IB via ib_insync
│   ├── price_adjustment.py  Ajuste Panama Canal para series continuas
│   └── resampler.py       Construcción multi-timeframe y features (ATR, vol relativo)
│
├── tests/
│   └── test_fase1.py      Tests de lógica pura (sin IB)
│
└── run_pipeline.py        Entry point principal del pipeline
```

## Requisitos

```bash
pip install ib_insync polars loguru psycopg2-binary
```

IB TWS o IB Gateway corriendo en:
- Puerto 7497 → paper trading
- Puerto 7496 → live

## Uso

```bash
# Descargar 3 años de NQ (paper trading)
python run_pipeline.py --symbol NQ --years 3 --port 7497

# Solo procesar datos ya descargados
python run_pipeline.py --symbol NQ --skip-download

# Micro NQ para menor riesgo durante el challenge
python run_pipeline.py --symbol MNQ --years 2 --port 7497
```

## Output

```
data/
├── raw/          Barras crudas por contrato (H25, M25, etc.)
├── adjusted/     Series continuas ajustadas con Panama Canal
└── final/        Multi-timeframe + features, listas para backtesting
```

## Tests

```bash
python tests/test_fase1.py    # sin dependencias externas
python -m pytest tests/ -v    # con pytest
```

## Conceptos clave

**Rollover automático**: CME vence contratos el tercer viernes de marzo, junio, septiembre y diciembre. El sistema cambia al front month 8 días antes del vencimiento.

**Panama Canal adjustment**: Elimina los gaps artificiales de precio que aparecen en los puntos de rollover. Sin esto, las estrategias de mean reversion ven saltos de $50-100 puntos que no existieron en el mercado real.

**Session boundaries**: Solo se usa la sesión regular (08:30-15:00 CT). Las barras tienen el campo `session` para filtrar explícitamente.

**Reglas Apex incorporadas**: El pipeline marca `is_complete=False` en barras en construcción. El módulo de riesgo (Fase 1 - Step 3) bloquea señales sobre barras incompletas.

## Storage (TimescaleDB)

```python
from storage.timescale import ensure_schema, write_bars, read_bars, row_counts

conn = "postgresql://user:pass@localhost:5432/trading"

# Primera vez: crear hypertable
ensure_schema(conn)

# Escribir datos del pipeline (upsert seguro)
write_bars(final_df, conn)

# Leer barras regulares de NQ en un rango
df = read_bars("NQ", "5 mins", start_dt, end_dt, conn, session="regular")

# Ver resumen de datos disponibles
print(row_counts(conn))
```

Tests de integración:
```bash
TIMESCALE_TEST_URL="postgresql://..." python -m pytest tests/test_timescale.py -v
```

## Próximos pasos (Fase 1 continuación)

- [x] `storage/timescale.py` — Escritura a TimescaleDB
- [ ] `storage/redis_cache.py` — Cache de últimas N barras
- [ ] `risk/apex_guardrails.py` — Trailing drawdown + consistency rule
- [ ] `backtest/engine.py` — Event-driven backtesting engine
