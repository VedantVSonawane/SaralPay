from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from saralpay_engine import Period
from saralpay_engine.attendance import parse_day, parse_month, summarise
from saralpay_engine.models import Head
from saralpay_engine.payload import load_run
from saralpay_engine.registers import (
    EMPLOYEE_FIELDS,
    Establishment,
    attendance_register_html,
    employee_register_html,
    wage_register_html,
    wage_row,
)

OCT = Period(2026, 10)
FIRM = Establishment("A & B Traders", lin="L-1")
RUN = load_run((Path(__file__).parent.parent / "sample" / "october-2026.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "typed,stored",
    [("p", "P"), (" wo ", "WO"), ("9:00-18:00", "09:00-18:00"), ("22:00 - 6:00", "22:00-06:00"),
     ("hd 9:00-13:00", "HD 09:00-13:00")],
)  # fmt: skip
def test_marks_are_tidied(typed, stored):
    assert str(parse_day(typed)) == stored
    assert parse_day(stored) == parse_day(typed)


@pytest.mark.parametrize("typed", ["X", "9-18", "25:00-26:00", "A 9:00-18:00", "9:00"])
def test_unknown_marks_are_refused(typed):
    with pytest.raises(ValueError):
        parse_day(typed)


def test_totals_and_days_not_marked():
    days = parse_month(["P", "HD", "A", "L", "WO", "PH", "9:00-18:00"], OCT)
    total = summarise(days, OCT)
    assert (total.worked, total.unpaid, total.unmarked) == (Decimal("2.5"), Decimal("1.5"), 24)


def test_days_outside_service_do_not_count():
    dates = (date(2026, 10, 3), date(2026, 10, 30))
    days = parse_month(["A"] * 31, OCT, *dates)
    assert days[1] is None and days[30] is None
    total = summarise(days, OCT, *dates)
    assert (total.unpaid, total.unmarked) == (28, 0)


def test_error_names_the_day():
    with pytest.raises(ValueError, match="02 Oct"):
        parse_month(["P", "?"], OCT)


def test_form_i_has_all_36_fields_and_escapes_text():
    assert len(EMPLOYEE_FIELDS) == 36
    html = employee_register_html(
        FIRM, [{"id": "E1", "name": "<b>Asha</b>", "date_of_birth": date(1992, 4, 10)}]
    )
    assert "<b>Asha" not in html and "A &amp; B Traders" in html and "10/04/1992" in html
    assert '<td class="n">36.</td><td>Remarks</td>' in html


def test_wage_register_adds_up():
    for slip in RUN.payslips:
        row = wage_row(slip)
        assert sum(row["earned"].values()) + row["overtime"] == slip.gross
        assert row["epf"] + row["esic"] + row["advance"] + row["others"] == slip.total_deductions
        assert sum(row["rate"].values()) == sum(i.amount for i in slip.employee.salary)
        assert list(row["rate"]) == [Head.BASIC, Head.DA, Head.ALLOWANCE]


def test_wage_register_leaves_unknown_days_blank():
    person = RUN.payslips[0].employee.id
    attendance = {person: parse_month(["P"] * 20 + ["A"] * 11, OCT)}
    html = wage_register_html(RUN, FIRM, attendance, date(2026, 11, 2))
    assert '<td class="n">20</td>' in html and "02/11/2026" in html
    assert all(f'<th class="c">({n})</th>' in html for n in range(1, 34))


def test_attendance_register_shows_only_what_was_recorded():
    person = RUN.payslips[0].employee.id
    html = attendance_register_html(RUN, FIRM, {person: parse_month(["9:00-18:00", "WO"], OCT)}, draft=True)
    assert "<td>09:00</td><td>18:00</td>" in html and '<td colspan="2">WO</td>' in html
    assert html.count('<th colspan="2">31</th>') == len(RUN.payslips) and "Draft" in html
    assert html.count("09:00") == 1
