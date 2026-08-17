# nq-trading-system

Sistema de señales para futuros NQ (Nasdaq 100), orientado a operar múltiples cuentas de
prop firm en Apex Trader Funding.

**No es un algo-trading autónomo.** Es un sistema de señales: la lógica genera señales que se
ejecutan vía TradingView → PickMyTrade → Apex. Esta distinción define las prioridades: el foco
está en detectar setups correctamente y validar reglas, no en gestionar órdenes de forma autónoma.

## Contexto de negocio

- **Instrumento:** NQ (contrato full, $20 USD/punto).
- **Prop firm:** Apex Trader Funding. Hasta 20 cuentas simultáneas replicando la misma señal.
- **Metodología:** ICT/SMC. Modelos de entrada basados en iFVG, con bias top-down y
  confirmación en temporalidades bajas.
- **Sesión operativa:** NY AM, 08:30–11:00 hora de Nueva York.

Las reglas de trading completas están en **`docs/playbook.md`**. Es la fuente de verdad para
cualquier lógica de estrategia. Leelo antes de implementar detectores o señales.

## Reglas de Apex — innegociables

Cualquier código que toque generación de señales, sizing o gestión de posición debe respetar:

- **Trailing max drawdown** — límite dinámico, no fijo. Se recalcula con el equity máximo.
- **Regla de consistencia 30%** — ningún día puede aportar más del 30% del profit total al
  momento del retiro.
- **Sin swing trading** — toda posición cierra dentro de la sesión.
- **Sin hedging entre cuentas** — todas las cuentas van en la misma dirección.

## Gestión de riesgo — parámetros fijos

| Parámetro | Valor |
|---|---|
| Riesgo por trade | 0.5% |
| Pérdida máxima diaria | 1% |
| Máximo de trades por día | 2 |
| Salida | 1 trade ganador → se cierra el día |
| R/R mínimo | 1:1 (objetivo 1:1.5–1:2) |

## Stack

- **Python 3.12**
- **Polars** para procesamiento de datos (no pandas)
- **TimescaleDB** para series temporales
- **Docker** para containerización
- **Redis** — solo a partir de Fase 3, no usar antes
- **TradingView + Pine Script** para señales en vivo
- **PickMyTrade** como puente de ejecución hacia Apex
- Entorno de desarrollo: **Windows / PowerShell**

## Estructura

```
config/          contracts.py, rollover.py
data_ingestion/  ib_downloader.py, price_adjustment.py (Panama), resampler.py
storage/         timescale.py
strategies/      Fase 2 — detectores e implementación de la lógica ICT/SMC
journal/         registro de sesiones de trading manual
docs/            playbook.md (reglas de trading), decisions.md (log de decisiones)
tests/           pytest
```

## Estado del proyecto

**Fase 1 — Fundamentos (en curso, avanzada).** Implementados y con tests pasando:
ingesta desde IB, ajuste de precios backward (Panama Canal), resampling, rollover de
contratos, persistencia en TimescaleDB.

**Fase 2 — Strategy Engine (siguiente).** Detectores ICT/SMC y lógica de señales.

**Fase 3 — Riesgo y monitoreo.** Acá entra Redis y el modelado de las reglas de Apex.

**Fase 4 — Producción.**

## Decisiones tomadas (no revisitar sin discusión explícita)

- **Sesión operativa: NY AM**, no London. London se marca como contexto (máximo y mínimo)
  pero no se opera.
- **Confirmación de entrada en temporalidades bajas:** 3m, 2m, 1m, 30s, 15s, aplicando
  *Highest Inversion Leg* (si hay iFVG en varias, vale el de mayor temporalidad). Esto implica
  que el backtest necesita datos de 15 segundos.
- **Redis va en Fase 3.** Solo aporta valor en trading en vivo, no en backtesting histórico.
- **Kill zones siempre definidas en hora de Nueva York**, convertidas a otras zonas horarias
  cuando haga falta — nunca al revés. Argentina no aplica DST y EE.UU. sí, así que la ventana
  se corre una hora dos veces al año.

## Convenciones

- Type hints en todas las funciones públicas.
- Docstrings en formato Google.
- Tests con pytest. Todo detector nuevo va con sus tests: los detectores ICT/SMC son la parte
  más propensa a error y se validan aisladamente antes de integrarse a una estrategia.
- Los parámetros numéricos de los detectores (qué es un swing point válido, cuándo dos máximos
  son "iguales", tamaño mínimo de FVG) **todavía no están definidos**. Ver §9 del playbook.
  No inventar valores por defecto sin marcarlos explícitamente como provisorios y configurables.
- Nada de valores hardcodeados para riesgo, horarios o parámetros de estrategia: van en `config/`.

## Cómo trabajamos

El diseño y las decisiones de arquitectura se discuten en Claude Chat; la implementación pasa
acá. Si una tarea requiere una decisión de diseño que no está en `docs/playbook.md` ni en este
archivo, preguntá antes de asumir — probablemente sea una decisión pendiente, no un detalle.
