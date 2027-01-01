"""Paying over income tax deducted, and a worksheet for the quarterly statement, Form 138.

The statement itself is made with the tax department's utility and filed on its portal. Form 130, the annual
certificate, can only be downloaded from that portal (rule 215), so SaralPay makes neither.
"""

import io
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from .models import Period
from .money import ZERO

SECTION_CODE = "1002"  # section 392, employees other than government employees
# The columns of Form 138, Annexure I, in order. The utility fills in the challan's serial number.
HEADINGS = (
    "Sl. No.", "Challan reference", "PAN of the employee", "Name of the employee", "Employee reference number",
    "Section code", "Date of payment", "Date of deduction", "Amount paid", "Total tax deducted",
    "Deposited (Yes/No)", "Total tax deposited", "Date of deposit", "Reason for higher deduction",
    "Wage month",
)  # fmt: skip


def tds_due(period: Period) -> date:
    """Rule 218: by the 7th of the month after deduction, and by 30 April for tax deducted in March."""
    if period.month == 3:
        return date(period.year, 4, 30)
    return date(period.year + period.month // 12, period.month % 12 + 1, 7)


def tds_note(period: Period) -> str:
    return (
        f"If you pay these wages after {period.end:%d %B}, it is due by the 7th of the month after you pay."
    )


def quarter(period: Period) -> tuple[Period, Period, Period]:
    """The quarter of wage months a month falls in."""
    first = (period.month - 1) // 3 * 3 + 1
    return tuple(Period(period.year, m) for m in range(first, first + 3))


def statement_due(period: Period) -> date:
    """Rule 219: 31 July, 31 October, 31 January and 31 May."""
    last = quarter(period)[-1]
    return {
        6: date(last.year, 7, 31),
        9: date(last.year, 10, 31),
        12: date(last.year + 1, 1, 31),
        3: date(last.year, 5, 31),
    }[last.month]


@dataclass(frozen=True)
class Deduction:
    """One employee's pay and tax for one month."""

    month: Period
    employee_id: str
    name: str
    pay: Decimal
    tax: Decimal
    pan: str = field(default="", repr=False)
    paid_on: date | None = None
    challan: str = ""
    deposited_on: date | None = None
    higher_rate: bool = False


def worksheet_xls(rows: Iterable[Deduction], notes: Iterable[str] = ()) -> bytes:
    import xlwt

    text, money = xlwt.easyxf(num_format_str="@"), xlwt.easyxf(num_format_str="0.00")
    book = xlwt.Workbook(encoding="utf-8")
    sheet = book.add_sheet("Annexure I")
    for c, heading in enumerate(HEADINGS):
        sheet.write(0, c, heading, text)

    def day(value):
        return f"{value:%d/%m/%Y}" if value else ""

    for r, x in enumerate(rows, 1):
        deposited = bool(x.tax and x.challan and x.deposited_on)
        cells = (
            r, x.challan if x.tax else "", x.pan, x.name, x.employee_id, SECTION_CODE,
            day(x.paid_on), day(x.paid_on) if x.tax else "", x.pay, x.tax,
            ("Yes" if deposited else "No") if x.tax else "", x.tax if deposited else ZERO,
            day(x.deposited_on) if deposited else "", "C" if x.higher_rate else "", f"{x.month.start:%b %Y}",
        )  # fmt: skip
        for c, value in enumerate(cells):
            if isinstance(value, Decimal):
                sheet.write(r, c, value, money)
            else:
                sheet.write(r, c, value, text) if isinstance(value, str) else sheet.write(r, c, value)
    if notes := list(notes):
        page = book.add_sheet("Check first")
        for r, note in enumerate(notes):
            page.write(r, 0, note, text)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()
