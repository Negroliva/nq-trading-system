"""
Contract specifications for CME futures.
Single source of truth for all contract parameters.
"""

from dataclasses import dataclass
from datetime import time


@dataclass(frozen=True)
class ContractSpec:
    symbol: str
    ib_symbol: str          # Symbol as IB expects it
    exchange: str
    currency: str
    tick_size: float        # Minimum price movement
    point_value: float      # USD per point
    tick_value: float       # USD per tick (tick_size * point_value)
    margin_approx: float    # Approximate initial margin (USD)
    rollover_offset_days: int  # Days before expiry to roll to next contract
    description: str


# CME Session boundaries (all times in CT = Chicago Time)
SESSION_REGULAR_OPEN  = time(8, 30)   # 08:30 CT
SESSION_REGULAR_CLOSE = time(15, 0)   # 15:00 CT
SESSION_GLOBEX_OPEN   = time(17, 0)   # 17:00 CT prior day
SESSION_GLOBEX_CLOSE  = time(16, 0)   # 16:00 CT

# CME quarterly expiry months
EXPIRY_MONTHS = [3, 6, 9, 12]  # March, June, September, December

CONTRACTS: dict[str, ContractSpec] = {
    "NQ": ContractSpec(
        symbol="NQ",
        ib_symbol="NQ",
        exchange="CME",
        currency="USD",
        tick_size=0.25,
        point_value=20.0,
        tick_value=5.0,       # 0.25 * 20 = $5 per tick
        margin_approx=19_800,
        rollover_offset_days=8,
        description="E-mini Nasdaq-100 Futures",
    ),
    "MNQ": ContractSpec(
        symbol="MNQ",
        ib_symbol="MNQ",
        exchange="CME",
        currency="USD",
        tick_size=0.25,
        point_value=2.0,
        tick_value=0.50,      # 0.25 * 2 = $0.50 per tick
        margin_approx=1_980,
        rollover_offset_days=8,
        description="Micro E-mini Nasdaq-100 Futures",
    ),
    "ES": ContractSpec(
        symbol="ES",
        ib_symbol="ES",
        exchange="CME",
        currency="USD",
        tick_size=0.25,
        point_value=50.0,
        tick_value=12.50,
        margin_approx=14_600,
        rollover_offset_days=8,
        description="E-mini S&P 500 Futures",
    ),
}


def get_contract(symbol: str) -> ContractSpec:
    if symbol not in CONTRACTS:
        raise ValueError(f"Unknown contract: {symbol}. Available: {list(CONTRACTS)}")
    return CONTRACTS[symbol]
