"""Daily attendance marks. Each day is one short text, so a month can be typed or pasted from Excel."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .models import Period
from .money import ZERO

# mark: (meaning, days worked, unpaid days)
MARKS = {
    "P": ("Present", Decimal(1), ZERO),
    "HD": ("Half day, other half unpaid", Decimal("0.5"), Decimal("0.5")),
    "A": ("Absent, unpaid", ZERO, Decimal(1)),
    "L": ("Paid leave", ZERO, ZERO),
    "WO": ("Weekly off", ZERO, ZERO),
    "PH": ("Public holiday", ZERO, ZERO),
}


@dataclass(frozen=True)
class Day:
    mark: str
    time_in: str = ""
    time_out: str = ""

    def __str__(self) -> str:
        times = f"{self.time_in}-{self.time_out}" if self.time_in else ""
        return times if times and self.mark == "P" else f"{self.mark} {times}".strip()


@dataclass(frozen=True)
class Summary:
    worked: Decimal
    unpaid: Decimal
    unmarked: int


def _clock(hours: str, minutes: str) -> str:
    if int(hours) > 23 or int(minutes) > 59:
        raise ValueError(f"{hours}:{minutes} is not a time. Use the 24-hour clock, such as 18:00.")
    return f"{int(hours):02}:{minutes}"


def parse_day(text: str) -> Day | None:
    """Accepts a mark (P), times (9:00-18:00, which means present) or both (HD 9:00-13:00)."""
    text = " ".join(str(text or "").upper().split())
    if not text:
        return None
    if text in MARKS:
        return Day(text)
    times = re.fullmatch(r"(?:(P|HD) )?(\d{1,2}):(\d\d) ?[-–] ?(\d{1,2}):(\d\d)", text)
    if not times:
        raise ValueError(f"{text[:20]!r} is not an attendance mark. Use {', '.join(MARKS)} or 9:00-18:00.")
    mark, *clock = times.groups()
    return Day(mark or "P", _clock(*clock[:2]), _clock(*clock[2:]))


def parse_month(
    marks: Sequence[str], period: Period, joined_on: date | None = None, left_on: date | None = None
) -> list[Day | None]:
    """One entry per day of the month. Marks outside the person's service are dropped."""
    days = []
    for number in range(1, period.days + 1):
        day = date(period.year, period.month, number)
        in_service = (not joined_on or day >= joined_on) and (not left_on or day <= left_on)
        try:
            parsed = parse_day(marks[number - 1]) if in_service and number <= len(marks) else None
        except ValueError as error:
            raise ValueError(f"{day:%d %b}: {error}") from None
        days.append(parsed)
    return days


def summarise(
    days: Sequence[Day | None], period: Period, joined_on: date | None = None, left_on: date | None = None
) -> Summary:
    start, end = max(period.start, joined_on or period.start), min(period.end, left_on or period.end)
    marked = [MARKS[d.mark] for d in days if d]
    return Summary(
        worked=sum((m[1] for m in marked), ZERO),
        unpaid=sum((m[2] for m in marked), ZERO),
        unmarked=(end - start).days + 1 - len(marked),
    )
