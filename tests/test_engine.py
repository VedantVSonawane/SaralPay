"""Expected values are worked by hand from the rules, with the arithmetic in comments."""

import time
from datetime import date
from decimal import Decimal as D
from pathlib import Path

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
from saralpay_engine.__main__ import load_run, render
from saralpay_engine.money import dec, inr
from saralpay_engine.rules import RuleNotFound

AUG, SEP, OCT, NOV = (Period(2026, m) for m in (8, 9, 10, 11))
FIRM = Firm("Test firm", headcount=25)


def person(basic="20000", hra=None, **kw):
    salary = [PayItem("Basic", basic, "wages")]
    if hra:
        salary.append(PayItem("HRA", hra, "excluded"))
    defaults = {
        "id": "E1",
        "name": "Test",
        "date_of_birth": date(1990, 1, 1),
        "uan": "100000000001",
        "esic_number": "1000000001",
    }
    return Employee(salary=tuple(salary), **{**defaults, **kw})


def slip(employee, period=OCT, firm=FIRM, **month):
    return calculate_payslip(firm, employee, MonthInput(**month), period)


def amount(result, code):
    lines = [x for x in (*result.earnings, *result.deductions, *result.employer) if x.code == code]
    return sum(x.amount for x in lines) if lines else None


def codes(result):
    return {w.code for w in result.warnings}


@pytest.mark.parametrize(
    "period,basic,expected",
    [
        (AUG, "14999", 1800),  # 1799.88
        (AUG, "15000", 1800),
        (AUG, "15001", 1800),
        (OCT, "15001", 1800),  # 1800.12
        (OCT, "24999", 3000),  # 2999.88
        (OCT, "25000", 3000),
        (OCT, "25001", 3000),
        (SEP, "15000", 1800),
        (SEP, "20000", 2080),  # 15000*16/30 + 20000*14/30 = 17333; 2079.96
        (SEP, "25000", 2360),  # 15000*16/30 + 25000*14/30 = 19667; 2360.04
        (SEP, "60000", 2360),
    ],
)
def test_epf_around_each_ceiling(period, basic, expected):
    assert amount(slip(person(basic), period), "EPF_EE") == expected


@pytest.mark.parametrize("period,pension,epf", [(AUG, 1250, 550), (OCT, 2083, 917), (SEP, 1638, 722)])
def test_employer_share_splits_into_pension_and_epf(period, pension, epf):
    result = slip(person("30000"), period)
    assert (amount(result, "EPS_ER"), amount(result, "EPF_ER")) == (pension, epf)


def test_ceiling_follows_days_in_service_in_the_change_month():
    assert amount(slip(person("60000", left_on=date(2026, 9, 16)), SEP), "EPF_EE") == 1800
    # Joined on the 17th: 60000*14/30 = 28000, all under the 25000 ceiling
    assert amount(slip(person("60000", joined_on=date(2026, 9, 17)), SEP), "EPF_EE") == 3000


def test_epf_on_actual_wages_keeps_pension_and_edli_capped():
    result = slip(person("40000", epf_on_actual_wages=True))
    assert amount(result, "EPF_EE") == 4800
    assert amount(result, "EPS_ER") == 2083
    assert amount(result, "EPF_ER") == 2717
    assert result.edli_wages == 25000


def test_pension_stops_at_58():
    before = slip(person("25000", date_of_birth=date(1968, 11, 1)))
    after = slip(person("25000", date_of_birth=date(1968, 10, 1)))
    # Turns 58 on 11 Oct: 25000*10/31 = 8065; 671.81
    during = slip(person("25000", date_of_birth=date(1968, 10, 11)))
    assert [amount(s, "EPS_ER") for s in (before, after, during)] == [2083, 0, 672]
    assert amount(after, "EPF_ER") == 3000


def test_ten_percent_epf_rate_and_invalid_rate():
    firm = Firm("F", 25, epf_rate="0.10")
    assert amount(slip(person("25000"), firm=firm), "EPF_EE") == 2500
    with pytest.raises(ValueError, match="not allowed"):
        slip(person(), firm=Firm("F", 25, epf_rate="0.11"))


@pytest.mark.parametrize(
    "basic,disabled,expected",
    [
        ("10000", False, 75),  # exactly 75, no rounding up
        ("20999", False, 158),  # 157.4925
        ("21000", False, 158),  # 157.50
        ("21001", False, None),
        ("21001", True, 158),  # 157.5075
        ("25000", True, 188),  # 187.50
        ("25001", True, None),
    ],
)
def test_esic_around_each_ceiling(basic, disabled, expected):
    assert amount(slip(person(basic, has_disability=disabled)), "ESIC_EE") == expected


def test_esic_continues_until_contribution_period_ends():
    raised = person("22000", esic_covered_at_period_start=True)
    assert amount(slip(raised, NOV), "ESIC_EE") == 165
    assert amount(slip(raised, OCT), "ESIC_EE") is None  # a new period begins
    assert "ESIC_PERIOD" in codes(slip(person("22000"), NOV))


def test_unpaid_leave_does_not_bring_someone_into_esic():
    assert amount(slip(person("31000"), unpaid_days="15"), "ESIC_EE") is None


def test_low_daily_wage_has_no_employee_esic():
    result = slip(person("4576"))  # 4576/26 = 176
    assert amount(result, "ESIC_EE") == 0
    assert result.esic_wages == 4576
    assert amount(slip(person("4602")), "ESIC_EE") == 35  # 177 a day; 34.515
    # The full month's rate is used, so unpaid leave does not change the answer
    assert amount(slip(person("4602"), unpaid_days="15"), "ESIC_EE") > 0


@pytest.mark.parametrize(
    "basic,hra,wages", [("15000", "15000", 15000), ("14999", "15001", 15000), ("9000", "21000", 15000)]
)
def test_excluded_pay_above_half_counts_as_wages(basic, hra, wages):
    result = slip(person(basic, hra, epf_member=False))
    assert result.statutory_wages.amount == wages
    assert ("WAGE_STRUCTURE" in codes(result)) == (D(basic) < 15000)


def test_employer_pf_share_counts_in_the_half_test():
    # The share is 12% of wages and half of it is added: W = 15000 + 0.06W = 15957.45, in whole-rupee shares
    result = slip(person("15000", "15000"))
    assert result.statutory_wages.amount == D("15957.50")
    assert amount(result, "EPF_EE") == 1915
    assert result.statutory_wages.base == 30000  # the ECR's gross leaves the share out
    assert "₹1,915" in result.statutory_wages.why
    assert not slip(person("20000", "15000")).warnings  # 15000 + 2400 is under half of 37400


def test_epfo_faq_example_for_september():
    # EPFO's FAQ, Q7, scenario C: ₹20,000 a month, in EPF, EPS and EDLI throughout
    result = slip(person("20000"), SEP)
    assert (amount(result, "EPF_EE"), amount(result, "EPS_ER"), amount(result, "EPF_ER")) == (2080, 1444, 636)


def test_deduction_limit_counts_hra_but_not_bonus():
    firm = Firm("F", 25, epf_registered=False, esic_registered=False)
    advance = (Advance("Advance", "50000", "50000"),)
    bonus = (PayItem("Statutory bonus", "5000", "excluded"),)
    result = slip(person("20000", "10000"), firm=firm, advances=advance, extras=bonus)
    assert amount(result, "ADVANCE") == 15000


def test_reimbursement_is_paid_but_is_not_wages():
    result = slip(person("20000"), extras=(PayItem("Travel claim", "900", "outside"),))
    assert result.gross == 20900
    assert result.statutory_wages.amount == 20000


def test_unpaid_days_and_overtime():
    # 20800*30/31 = 20129.03; overtime 20800/208 * 2 * 5 = 1000
    result = slip(person("20800"), unpaid_days="1", overtime_hours="5")
    assert result.gross == D("21129.03")
    assert amount(result, "OVERTIME") == 1000


def test_advance_recovery():
    advance = Advance("Advance", "500", "1000")
    result = slip(person("20000"), advances=(advance,))
    assert amount(result, "ADVANCE") == 500
    assert result.net == 20000 - 2400 - 150 - 500


def test_advance_recovery_stops_at_half_of_wages():
    result = slip(person("20000"), advances=(Advance("Advance", "50000", "9000"),))
    assert amount(result, "ADVANCE") == 10000 - 2400 - 150
    assert result.total_deductions == 10000
    assert "ADVANCE_LIMITED" in codes(result)


def test_every_statutory_deduction_shows_base_rate_and_rule():
    result = slip(person("20000"))
    for line in (*result.deductions, *result.employer):
        assert line.why and line.base and line.rate and line.rule_ids


def test_missing_numbers_block_filing():
    result = slip(person(uan="", esic_number="12"))
    assert {"UAN", "ESIC_NUMBER"} <= {w.code for w in result.warnings if w.blocking}
    assert not slip(person()).warnings


def test_unpaid_month_has_no_contributions():
    result = slip(person(), unpaid_days="31")
    assert (result.gross, result.net, result.deductions) == (0, 0, ())


def test_firm_charges_use_totals():
    people = [person("20000", id=f"E{i}") for i in range(3)]
    run = calculate_run(FIRM, people, {}, OCT)
    charges = {c.code: c.amount for c in run.firm_charges}
    # 60000 * 0.5% = 300, below the 500 minimum for admin; 60000 * 3.25% = 1950
    assert charges == {"EDLI": 300, "EPF_ADMIN": 500, "ESIC_ER": 1950}


def test_run_is_all_or_nothing():
    people = [person(id="A"), person(id="B")]
    with pytest.raises(ValueError, match="unpaid days"):
        calculate_run(FIRM, people, {"B": MonthInput(unpaid_days="40")}, OCT)
    with pytest.raises(ValueError, match="same ID"):
        calculate_run(FIRM, [person(), person()], {}, OCT)
    with pytest.raises(ValueError, match="unknown"):
        calculate_run(FIRM, people, {"Z": MonthInput()}, OCT)


def test_bad_inputs_are_refused():
    with pytest.raises(TypeError):
        PayItem("Basic", 100.5, "wages")
    with pytest.raises(ValueError):
        dec("NaN")
    with pytest.raises(ValueError):
        PayItem("Basic", "-1", "wages")
    with pytest.raises(ValueError, match="not employed"):
        slip(person(left_on=date(2026, 9, 30)))
    with pytest.raises(RuleNotFound):
        slip(person(), Period(2025, 10))  # before the Code on Wages took effect


def test_headcount_warning():
    run = calculate_run(Firm("F", 20, epf_registered=False, esic_registered=False), [person()], {}, OCT)
    assert {w.code for w in run.warnings} == {"EPF_REGISTRATION", "ESIC_REGISTRATION"}


def test_sample_payroll():
    text = (Path(__file__).parent.parent / "sample/september-2026.json").read_text(encoding="utf-8")
    run = load_run(text)
    asha, ravi, imran = run.payslips
    assert asha.net == 20000 - 2080 - 150 - 1000
    assert ravi.net == 42000 - 2360
    # Full month: 6000 + (12000 + PF 1149 - 6000)/2 = 9574.50, the overtime base: 9574.50/208*2*4 = 368.25
    # Basic 5800 + HRA 11600 + 368.25 = 17768.25; with PF of 1134, half of 18902.25 is wages
    assert imran.statutory_wages.amount == D("9451.13")
    assert imran.net == D("17768.25") - 1134 - 71
    assert "Imran Shaikh" in render(run)


def test_indian_number_format():
    assert [inr(D(x)) for x in ("999", "1000", "1234567.5", "-100000")] == [
        "₹999",
        "₹1,000",
        "₹12,34,567.50",
        "-₹1,00,000",
    ]


def test_hundred_employees_within_ten_seconds():
    people = [person(id=f"E{i}") for i in range(100)]
    began = time.perf_counter()
    calculate_run(FIRM, people, {}, SEP)
    assert time.perf_counter() - began < 10
