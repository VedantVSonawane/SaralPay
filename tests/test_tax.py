"""Income tax on salary, with every expected amount worked out by hand from the 2026-27 rates."""

import json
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
from saralpay_engine.filing import dues
from saralpay_engine.models import TaxInput
from saralpay_engine.payload import load_run, run_from_dict
from saralpay_engine.registers import Establishment, wage_register_html
from saralpay_engine.rules import rule_on
from saralpay_engine.tax import annual_tax, tax_year_name
from saralpay_engine.tds import Deduction, quarter, statement_due, tds_due, worksheet_xls

RULE = rule_on("income_tax", date(2026, 4, 30))
FIRM = Firm("F", 5, epf_registered=False, esic_registered=False, deduct_tds=True)
APR, NOV, DEC, MAR = Period(2026, 4), Period(2026, 11), Period(2026, 12), Period(2027, 3)
D = Decimal


def person(basic="120000", **kw):
    return Employee(**{"id": "E1", "name": "Test", "salary": (PayItem("Basic", basic, "wages"),), **kw})


def slip(employee, period=APR, firm=FIRM, tax=None, **month):
    return calculate_payslip(firm, employee, MonthInput(tax=TaxInput(**(tax or {})), **month), period)


def tds(result):
    return next(x for x in result.deductions if x.code == "TDS")


def codes(result):
    return {w.code: w.blocking for w in result.warnings if w.code.startswith("TDS")}


@pytest.mark.parametrize(
    "income,tax",
    [
        (400000, 0),
        (1200000, 0),  # the rebate covers all ₹60,000
        (1200010, 10),  # marginal relief: ₹10 over, ₹10 of tax, plus cess
        (1210000, 10400),  # slabs give 61,500, relief caps it at 10,000
        (1365000, 88140),  # 20,000 + 40,000 + 24,750
        (2400000, 312000),  # 3,00,000
        (5000000, 1123200),  # 10,80,000
        (5100000, 1227200),  # 11,10,000 + 10% is over 10,80,000 + 1,00,000
        (6000000, 1578720),  # 13,80,000 + 10%
        (10100000, 3055520),  # relief at one crore: 25,80,000 x 1.1 + 1,00,000 = 29,38,000 is the cap
    ],
)
def test_default_regime(income, tax):
    assert annual_tax(RULE, D(income)) == tax


@pytest.mark.parametrize(
    "income,age,tax",
    [
        (500000, 30, 0),
        (500010, 30, 13000),  # no marginal relief here
        (1000000, 30, 117000),
        (1000000, 60, 114400),
        (1000000, 80, 104000),
    ],
)
def test_old_regime(income, age, tax):
    assert annual_tax(RULE, D(income), old_regime=True, age=age) == tax


def test_tax_is_spread_over_the_year():
    result = slip(person())
    assert tds(result).amount == 7345  # 14,40,000 - 75,000 = 13,65,000; 88,140 / 12
    assert "₹13,65,000" in tds(result).why and "12 months" in tds(result).why
    assert result.net == 120000 - 7345


def test_a_whole_year_adds_up_even_with_a_bonus_and_unpaid_leave():
    pay = tax = D(0)
    for n in range(12):
        period = Period(2026 + (n + 3) // 12, (n + 3) % 12 + 1)
        month = {"extras": (PayItem("Bonus", "60000", "excluded"),)} if n == 6 else {}
        month |= {"unpaid_days": period.days} if n == 9 else {}
        result = slip(person(), period, tax={"earlier_pay": pay, "earlier_tax": tax}, **month)
        pay, tax = pay + result.gross, tax + tds(result).amount
    assert pay == 120000 * 11 + 60000
    assert tax == 78780  # 13,80,000 - 75,000 = 13,05,000; 75,750 and 4% cess


def test_low_pay_shows_why_nothing_is_deducted():
    result = slip(person("42000"))
    assert tds(result).amount == 0 and "No tax is due" in tds(result).why
    assert not codes(result)


def test_reimbursement_is_not_taxed():
    claim = (PayItem("Claim", "50000", "outside"),)
    assert tds(slip(person(), extras=claim)).amount == 7345


def test_pay_and_tax_from_elsewhere():
    tax = {"outside_pay": "960000", "outside_tax": "58760"}
    assert tds(slip(person(), DEC, tax=tax)).amount == 7345
    # 2,00,000 of declared interest: 15,65,000 is taxed 1,14,750 + 4% = 1,19,340
    assert tds(slip(person(), tax={"other_income": "200000"})).amount == 9945
    assert tds(slip(person(), tax={"other_income": "200000", "other_tax": "20000"})).amount == 8278


def test_missing_months_block_only_when_tax_is_due():
    assert codes(slip(person(), DEC, tax={"missing_months": 8})) == {"TDS_HISTORY": True}
    assert codes(slip(person("42000"), DEC, tax={"missing_months": 8})) == {}


def test_someone_who_joins_or_leaves_is_taxed_on_the_months_worked():
    assert tds(slip(person(joined_on=date(2026, 11, 1)), NOV)).amount == 0  # 5 months, 6,00,000
    leaving = person("300000", left_on=date(2026, 6, 15))
    # 3,00,000 x 2.5 = 7,50,000, under the rebate limit
    assert tds(slip(leaving)).amount == 0
    last = slip(person("300000", left_on=MAR.end), MAR, tax={"earlier_pay": "3300000", "earlier_tax": "0"})
    assert "due this month" in tds(last).why


def test_old_regime_counts_claims_and_profession_tax():
    firm = Firm("F", 5, epf_registered=False, esic_registered=False, deduct_tds=True, state="Maharashtra",
                pt_registered=True)  # fmt: skip
    chosen = {"old_regime": True, "claims": "150000"}
    result = slip(person("100000", gender="Male"), firm=firm, tax=chosen)
    # 12,00,000 - 50,000 - 2,500 - 1,50,000 = 9,97,500: 12,500 + 99,500 = 1,12,000 + 4% = 1,16,480
    assert tds(result).amount == 9707
    assert "₹2,500 Profession Tax" in tds(result).why
    # Claims do nothing in the default regime
    assert tds(slip(person(), tax={"claims": "150000"})).amount == 7345


def test_missing_pan():
    result = slip(person(), tax={"has_pan": False})
    assert tds(result).amount == 24000 and codes(result) == {"TDS_PAN": False}
    assert codes(slip(person("42000"), tax={"has_pan": False})) == {}


def test_tax_never_exceeds_the_pay_left_and_comes_before_advances():
    result = slip(person(), MAR, tax={"earlier_pay": "1320000"}, unpaid_days="30")
    assert result.net < 1 and codes(result) == {"TDS_LIMITED": False}
    result = slip(person(), advances=(Advance("Advance", "90000", "90000"),))
    assert result.total_deductions == 60000


def test_trying_a_salary_uses_twelve_equal_months():
    assert tds(slip(person(), DEC, tax={"full_year": True})).amount == 7345


def test_off_or_outside_the_recorded_year():
    off = Firm("F", 5, epf_registered=False, esic_registered=False)
    assert all(x.code != "TDS" for x in slip(person(), firm=off).deductions)
    assert "TDS_OFF" in {w.code for w in calculate_run(off, [person()], {}, APR).warnings}
    assert "TDS_OFF" not in {w.code for w in calculate_run(off, [person("50000")], {}, APR).warnings}
    for period in (Period(2026, 3), Period(2027, 4)):
        assert "TDS_YEAR" in {w.code for w in calculate_run(FIRM, [person()], {}, period).warnings}
    assert not any(x.code == "TDS" for x in slip(person(), Period(2026, 3)).deductions)


def test_dates():
    assert [tax_year_name(p) for p in (APR, MAR)] == ["2026-27", "2026-27"]
    assert [tds_due(p) for p in (APR, DEC, MAR)] == [date(2026, 5, 7), date(2027, 1, 7), date(2027, 4, 30)]
    assert [p.month for p in quarter(DEC)] == [10, 11, 12]
    assert [statement_due(Period(2026, m)) for m in (4, 9, 12)] == [
        date(2026, 7, 31), date(2026, 10, 31), date(2027, 1, 31)]  # fmt: skip
    assert statement_due(Period(2027, 2)) == date(2027, 5, 31)


def test_dues_and_register():
    run = calculate_run(FIRM, [person()], {}, APR)
    assert [(d["name"], d["total"], d["due"]) for d in dues(run)] == [
        ("Income tax (TDS)", 7345, date(2026, 5, 7))
    ]
    html = wage_register_html(run, Establishment("F"), {})
    assert "7,345" in html and "others (27)" not in html


def test_json_round_trip():
    text = """{"firm": {"name": "F", "headcount": 5, "epf_registered": false, "esic_registered": false,
      "deduct_tds": true}, "period": {"year": 2026, "month": 4},
      "employees": [{"id": "E1", "name": "T", "salary": [{"name": "Basic", "amount": "120000", "treatment": "wages"}]}],
      "months": {"E1": {"tax": {"has_pan": false, "other_income": "5"}}}}"""
    assert tds(load_run(text).payslips[0]).amount == 24000
    with pytest.raises(ValueError, match="negative"):
        run_from_dict({**json.loads(text), "months": {"E1": {"tax": {"claims": "-1"}}}})


def test_quarterly_worksheet():
    xlrd = pytest.importorskip("xlrd")
    rows = [
        Deduction(
            DEC, "E1", "A", D("120000"), D("7345"), "ABCDE1234F", date(2026, 12, 31), "C1", date(2027, 1, 6)
        ),
        Deduction(DEC, "E2", "B", D("42000"), D("0"), "", date(2026, 12, 31)),
        Deduction(DEC, "E3", "C", D("120000"), D("24000"), "", date(2026, 12, 31), higher_rate=True),
    ]
    sheet = xlrd.open_workbook(file_contents=worksheet_xls(rows, ["Check"])).sheet_by_index(0)
    first, second, third = (sheet.row_values(r) for r in (1, 2, 3))
    assert first[1:13] == ["C1", "ABCDE1234F", "A", "E1", "1002", "31/12/2026", "31/12/2026", 120000.0, 7345.0,
                           "Yes", 7345.0, "06/01/2027"]  # fmt: skip
    assert second[7] == "" and second[10] == ""
    assert third[10] == "No" and third[13] == "C"
