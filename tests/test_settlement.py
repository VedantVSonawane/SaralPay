"""Final settlement, with every expected amount worked out by hand."""

from datetime import date
from decimal import Decimal

import pytest

from saralpay_engine import (
    Advance,
    Employee,
    Firm,
    MonthInput,
    PayItem,
    Period,
    calculate_payslip,
    calculate_run,
)
from saralpay_engine.models import Settlement
from saralpay_engine.output import build_files
from saralpay_engine.payload import run_from_dict, run_to_dict
from saralpay_engine.registers import Establishment, wage_register_html
from saralpay_engine.settlement import REASONS, deadlines, service, settlement_html

D = Decimal
DEC = Period(2026, 12)
FIRM = Firm("F", 12, epf_registered=False, esic_registered=False, gratuity_applies=True)


def person(basic="30000", **kw):
    salary = (PayItem("Basic", basic, "wages"),)
    return Employee(
        **{"id": "E1", "name": "Test", "salary": salary, "joined_on": date(2020, 1, 10), "left_on": date(2026, 12, 15), **kw}
    )  # fmt: skip


def slip(employee=None, firm=FIRM, reason="Resigned", days="12", paid=None, **month):
    settled = Settlement(reason, days, **(paid or {}))
    return calculate_payslip(firm, employee or person(), MonthInput(settlement=settled, **month), DEC)


def amount(result, code):
    lines = (*result.earnings, *result.deductions)
    return (
        sum((x.amount for x in lines if x.code == code), D(0)) if any(x.code == code for x in lines) else None
    )


def codes(result):
    return {w.code: w.blocking for w in result.warnings if w.code.startswith(("SETTLEMENT", "GRATUITY"))}


@pytest.mark.parametrize(
    "joined,left,expected",
    [
        (date(2020, 1, 10), date(2026, 12, 15), (6, 340, True)),
        (date(2021, 12, 16), date(2026, 12, 15), (5, 0, False)),  # five years exactly
        (date(2021, 12, 17), date(2026, 12, 15), (4, 364, True)),  # a day short
        (date(2020, 1, 1), date(2026, 6, 30), (6, 181, False)),  # six months is not more than six months
        (date(2020, 1, 1), date(2026, 7, 1), (6, 182, True)),
        (date(2024, 2, 29), date(2026, 2, 28), (2, 0, False)),
        (date(2026, 12, 1), date(2026, 12, 15), (0, 15, False)),
    ],
)
def test_service(joined, left, expected):
    assert service(joined, left) == expected


def test_resignation_after_almost_seven_years():
    result = slip()
    assert amount(result, "EARNING") == D("14516.13")  # 30,000 x 15/31
    assert amount(result, "LEAVE") == 13846  # 30,000 / 26 x 12
    assert amount(result, "GRATUITY") == 121154  # 30,000 x 15/26 x 7
    assert result.gross == D("149516.13")
    assert codes(result) == {}


def test_gratuity_needs_five_years_except_where_the_law_says_otherwise():
    short = {"joined_on": date(2024, 12, 16)}  # two years exactly
    assert amount(slip(person(**short)), "GRATUITY") == 0
    assert amount(slip(person(**short), reason="Left a fixed-term contract"), "GRATUITY") == 34615
    assert amount(slip(person(**short), reason="Died"), "GRATUITY") == 34615
    assert amount(slip(person(**short), reason="Disabled"), "GRATUITY") == 34615
    recent = {"joined_on": date(2026, 2, 1)}
    assert amount(slip(person(**recent), reason="Left a fixed-term contract"), "GRATUITY") == 0
    # 318 of 365 days: 30,000 x 15/26 x 318/365
    assert amount(slip(person(**recent), reason="Died"), "GRATUITY") == 15079


def test_just_under_five_years_is_pointed_out():
    result = slip(person(joined_on=date(2022, 4, 1)))  # 4 years, 259 days
    assert amount(result, "GRATUITY") == 0 and codes(result) == {"GRATUITY_NEAR": False}
    assert codes(slip(person(joined_on=date(2022, 6, 1)))) == {}


def test_gratuity_stops_at_twenty_lakh():
    result = slip(person("400000", joined_on=date(2010, 1, 1)))
    assert amount(result, "GRATUITY") == 2000000


def test_gratuity_uses_statutory_wages():
    salary = (PayItem("Basic", "10000", "wages"), PayItem("HRA", "20000", "excluded"))
    result = slip(person(salary=salary))
    assert amount(result, "GRATUITY") == 60577  # 15,000 counts as wages: x 15/26 x 7


def test_small_firm_and_missing_details():
    small = Firm("F", 5, epf_registered=False, esic_registered=False)
    assert amount(slip(firm=small), "GRATUITY") is None and codes(slip(firm=small)) == {}
    off = Firm("F", 12, epf_registered=False, esic_registered=False)
    assert codes(slip(firm=off)) == {"GRATUITY_OFF": False}
    assert codes(slip(person(joined_on=None))) == {"GRATUITY_JOINED": True}
    assert codes(slip(reason="")) == {"SETTLEMENT_REASON": True}
    assert codes(slip(days="0")) == {"SETTLEMENT_LEAVE": False}
    assert codes(slip(reason="Retrenched")) == {"SETTLEMENT_RETRENCHED": False}
    assert codes(slip(reason="Dismissed")) == {"GRATUITY_DISMISSED": False}
    with pytest.raises(ValueError, match="unknown reason"):
        slip(reason="Bored")


def test_nothing_changes_for_someone_who_is_not_leaving():
    stays = person(left_on=None)
    assert slip(stays) == calculate_payslip(FIRM, stays, slip(stays).month, DEC)
    assert not slip(stays).settled and amount(slip(stays), "LEAVE") is None
    later = person(left_on=date(2027, 1, 5))
    assert not slip(later).settled


def test_settlement_is_outside_epf_esic_and_profession_tax():
    firm = Firm("F", 22, state="Maharashtra", pt_registered=True, gratuity_applies=True)
    who = person("14000", gender="Male", epf_member=True)
    with_it, without = slip(who, firm), calculate_payslip(firm, who, MonthInput(), DEC)
    for code in ("EPF_EE", "ESIC_EE", "PT"):
        assert amount(with_it, code) == amount(without, code)
    assert with_it.statutory_wages == without.statutory_wages


def test_income_tax_on_the_taxable_part_only():
    firm = Firm("F", 12, epf_registered=False, esic_registered=False, gratuity_applies=True, deduct_tds=True)
    result = slip(firm=firm)
    assert result.tax_free == 12000 + 121154  # leave: 30,000 x 12/30
    line = next(x for x in result.deductions if x.code == "TDS")
    assert line.base == D("14516.13") + 1846
    died = slip(firm=firm, reason="Died")
    assert next(x for x in died.deductions if x.code == "TDS").base == D("14516.13")


def test_the_whole_advance_is_recovered_within_the_limit():
    result = slip(advances=(Advance("Advance", "5000", "1000"),))
    assert amount(result, "ADVANCE") == 5000
    result = slip(advances=(Advance("Advance", "50000", "1000"),))
    assert amount(result, "ADVANCE") == D("7258.07")  # half of this month's 14,516.13
    assert "Agree with them" in next(w for w in result.warnings if w.code == "ADVANCE_LIMITED").message


def test_deadlines():
    tuesday = date(2026, 12, 15)
    assert deadlines(tuesday, "Resigned") == {
        "wages": date(2026, 12, 17), "leave": date(2026, 12, 17), "gratuity": date(2027, 1, 14)}  # fmt: skip
    assert deadlines(date(2026, 12, 19), "Dismissed")["wages"] == date(2026, 12, 22)  # skips Sunday
    retired = deadlines(date(2026, 12, 31), "Retired")
    assert (retired["wages"], retired["leave"]) == (date(2027, 1, 7), date(2027, 3, 1))


def test_money_already_paid():
    paid = {"paid_amount": "100000", "paid_on": date(2026, 12, 17)}
    run = calculate_run(
        FIRM, [person()], {"E1": MonthInput(settlement=Settlement("Resigned", "12", **paid))}, DEC
    )
    shown = run_to_dict(run)["payslips"][0]["settlement"]
    assert shown["to_pay"] == "49516.13" and shown["due"]["wages"] == "2026-12-17"
    assert codes(slip(paid={"paid_amount": "100000"})) == {"SETTLEMENT_PAID_ON": True}
    assert codes(slip(paid={**paid, "paid_amount": "200000"})) == {"SETTLEMENT_OVERPAID": False}
    html = settlement_html(run, run.payslips[0], date(2026, 12, 17), draft=True)
    assert "Draft" in html and "1,21,154" in html and "49,516.13" in html and "6 years and 340 days" in html


@pytest.mark.parametrize("reason", REASONS)
def test_json_files_and_register(reason):
    data = {
        "firm": {"name": "F", "headcount": 12, "epf_registered": False, "esic_registered": False, "gratuity_applies": True},
        "period": {"year": 2026, "month": 12},
        "employees": [
            {"id": "E1", "name": "A<b>", "joined_on": "2020-01-10", "left_on": "2026-12-15",
             "salary": [{"name": "Basic", "amount": "30000", "treatment": "wages"}]},
            {"id": "E2", "name": "Stays", "salary": [{"name": "Basic", "amount": "30000", "treatment": "wages"}]},
        ],
        "months": {"E1": {"settlement": {"reason": reason, "leave_days": "12", "paid_on": None}}},
    }  # fmt: skip
    run = run_from_dict(data)
    first, second = run_to_dict(run)["payslips"]
    assert "settlement" in first and "settlement" not in second
    files, _ = build_files(run, date(2026, 12, 17))
    page = files["settlements/2026-12-E1.html"].decode()
    assert "A&lt;b&gt;" in page and "A<b>" not in page
    assert "settlements/2026-12-E2.html" not in files
    register = wage_register_html(run, Establishment("F"), {})
    assert "Unused leave 13,846" in register and "Gratuity" in register
