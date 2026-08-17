"""
CME futures rollover calendar.

CME futures expire on the third Friday of the expiry month.
Apex/traders roll 8 days before expiry (configurable per contract).

This module resolves:
- Which contract month is the front month for a given date
- The exact expiry date for any contract month
- The rollover date (when to switch from front to next)
"""

from datetime import date, timedelta
import calendar


EXPIRY_MONTHS = [3, 6, 9, 12]


def third_friday(year: int, month: int) -> date:
    """Return the third Friday of the given month."""
    # Find first Friday
    first_day = date(year, month, 1)
    # weekday(): Monday=0 ... Friday=4
    days_to_friday = (4 - first_day.weekday()) % 7
    first_friday = first_day + timedelta(days=days_to_friday)
    return first_friday + timedelta(weeks=2)


def expiry_date(year: int, month: int) -> date:
    """CME futures expire on the third Friday of the expiry month."""
    return third_friday(year, month)


def front_month(as_of: date, rollover_offset_days: int = 8) -> tuple[int, int]:
    """
    Return (year, month) of the front month contract as of a given date.

    The front month rolls rollover_offset_days before the expiry date.
    Example: if expiry is March 21 and offset is 8, roll happens March 13.
    """
    for year in [as_of.year, as_of.year + 1]:
        for month in EXPIRY_MONTHS:
            exp = expiry_date(year, month)
            roll_date = exp - timedelta(days=rollover_offset_days)
            if as_of < roll_date:
                return year, month

    # Should never reach here for reasonable dates
    raise RuntimeError(f"Could not determine front month for {as_of}")


def contract_code(year: int, month: int) -> str:
    """
    Return the standard CME contract code letter + 2-digit year.
    E.g. March 2025 → H25, June 2025 → M25
    """
    month_codes = {3: "H", 6: "M", 9: "U", 12: "Z"}
    return f"{month_codes[month]}{str(year)[-2:]}"


def rollover_schedule(start: date, end: date, offset_days: int = 8) -> list[dict]:
    """
    Generate the full rollover schedule between two dates.
    Returns list of {from_contract, to_contract, rollover_date, expiry_date}.
    """
    schedule = []
    current = start

    while current <= end:
        yr, mo = front_month(current, offset_days)
        exp = expiry_date(yr, mo)
        roll = exp - timedelta(days=offset_days)

        entry = {
            "contract": contract_code(yr, mo),
            "expiry_date": exp,
            "rollover_date": roll,
        }

        if not schedule or schedule[-1]["contract"] != entry["contract"]:
            schedule.append(entry)

        # Jump to day after rollover to find next contract
        current = roll + timedelta(days=1)

    return schedule


if __name__ == "__main__":
    # Quick sanity check
    today = date.today()
    yr, mo = front_month(today)
    print(f"Front month as of {today}: {contract_code(yr, mo)}")
    print(f"Expiry: {expiry_date(yr, mo)}")
    print(f"Rollover date: {expiry_date(yr, mo) - timedelta(days=8)}")

    print("\nNext 4 rollovers:")
    from datetime import date
    schedule = rollover_schedule(today, date(today.year + 1, 12, 31))
    for s in schedule[:4]:
        print(f"  {s['contract']}  rollover={s['rollover_date']}  expiry={s['expiry_date']}")
