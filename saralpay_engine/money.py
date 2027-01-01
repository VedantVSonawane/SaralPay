"""Money helpers. Amounts are Decimal rupees; binary floats are rejected."""

from datetime import date
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal, InvalidOperation

PAISA = Decimal("0.01")
RUPEE = Decimal(1)
ZERO = Decimal(0)


def dec(value) -> Decimal:
    if isinstance(value, float):
        raise TypeError("Use a string, int or Decimal for money, not a float")
    try:
        number = Decimal(value)
    except InvalidOperation:
        raise ValueError(f"Not a number: {value!r}") from None
    if not number.is_finite():
        raise ValueError(f"Not a usable number: {value}")
    return number


def to_paisa(value: Decimal) -> Decimal:
    return value.quantize(PAISA, ROUND_HALF_UP)


def nearest_rupee(value: Decimal) -> Decimal:
    return value.quantize(RUPEE, ROUND_HALF_UP)


def next_rupee(value: Decimal) -> Decimal:
    return value.quantize(RUPEE, ROUND_CEILING)


def inr(value: Decimal) -> str:
    """Format with Indian digit grouping: 1234567.5 -> ₹12,34,567.50"""
    sign = "-" if value < 0 else ""
    whole, paise = f"{abs(to_paisa(value)):.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    text = ",".join([*groups, tail])
    return f"{sign}₹{text}" + ("" if paise == "00" else f".{paise}")


def age_on(born: date, day: date) -> int:
    return day.year - born.year - ((day.month, day.day) < (born.month, born.day))


def percent(rate: Decimal) -> str:
    return f"{(rate * 100).normalize():f}%"
