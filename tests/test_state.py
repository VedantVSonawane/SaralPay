"""Maharashtra's Profession Tax and Labour Welfare Fund, and the forms that change with the State."""

from datetime import date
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
from saralpay_engine.filing import dues, summary_text
from saralpay_engine.payload import load_run
from saralpay_engine.payslip import payslip_html
from saralpay_engine.registers import (
    Establishment,
    attendance_register_html,
    employee_register_html,
    wage_register_html,
    wage_row,
)

NOV, DEC, FEB, JUN = Period(2026, 11), Period(2026, 12), Period(2027, 2), Period(2027, 6)
FIRM = Firm("F", 25, epf_registered=False, esic_registered=False, state="Maharashtra", pt_registered=True,
            lwf_registered=True)  # fmt: skip


def person(basic="20000", gender="Male", **kw):
    return Employee(
        **{"id": "E1", "name": "Test", "salary": (PayItem("Basic", basic, "wages"),), "gender": gender, **kw}
    )


def slip(employee, period=NOV, firm=FIRM, **month):
    return calculate_payslip(firm, employee, MonthInput(**month), period)


def amount(result, code):
    return sum(x.amount for x in (*result.deductions, *result.employer) if x.code == code)


@pytest.mark.parametrize(
    "gender,basic,november,february",
    [
        ("Male", "7500", 0, 0),
        ("Male", "7501", 175, 175),
        ("Male", "10000", 175, 175),
        ("Male", "10001", 200, 300),
        ("Female", "25000", 0, 0),
        ("Female", "25001", 200, 300),
    ],
)
def test_profession_tax_slabs(gender, basic, november, february):
    assert [amount(slip(person(basic, gender), p), "PT") for p in (NOV, FEB)] == [november, february]


def test_a_year_of_profession_tax_is_2500():
    months = [Period(2026, m) for m in range(4, 13)] + [Period(2027, m) for m in range(1, 4)]
    assert sum(amount(slip(person(), p), "PT") for p in months) == 2500


def test_profession_tax_counts_regular_pay_only():
    extras = (PayItem("Statutory bonus", "9000", "excluded"), PayItem("Claim", "9000", "outside"))
    assert amount(slip(person("7500"), extras=extras), "PT") == 0
    hra = Employee(
        "E1", "T", (PayItem("Basic", "7000", "wages"), PayItem("HRA", "4000", "excluded")), gender="Male"
    )
    assert amount(slip(hra), "PT") == 200
    assert amount(slip(person("20000"), unpaid_days="30"), "PT") == 0


def test_profession_tax_exemptions():
    assert amount(slip(person(pt_exempt=True)), "PT") == 0
    assert amount(slip(person(date_of_birth=date(1961, 11, 30))), "PT") == 0  # 65 on the last day
    assert amount(slip(person(date_of_birth=date(1961, 12, 1))), "PT") == 200


def test_missing_gender_blocks_only_when_it_changes_the_tax():
    def gender_warning(basic, gender=""):
        return [w.blocking for w in slip(person(basic, gender)).warnings if w.code == "PT_GENDER"]

    assert gender_warning("20000") == [True]
    assert gender_warning("7500") == gender_warning("30000") == []
    assert gender_warning("20000", "Transgender") == [False]


def test_welfare_fund_twice_a_year_for_those_on_the_register():
    assert [amount(slip(person(), p), "LWF_EE") for p in (NOV, DEC, JUN)] == [0, 25, 25]
    assert amount(slip(person(), DEC), "LWF_ER") == 75
    assert amount(slip(person(left_on=date(2026, 12, 30)), DEC), "LWF_ER") == 0
    assert amount(slip(person(left_on=date(2026, 12, 31)), DEC), "LWF_ER") == 75
    assert amount(slip(person(joined_on=date(2026, 12, 31)), DEC), "LWF_ER") == 75
    assert amount(slip(person(lwf_excluded=True), DEC), "LWF_ER") == 0


def test_welfare_fund_is_still_due_without_pay():
    result = slip(person(), DEC, unpaid_days="31")
    assert (result.net, amount(result, "LWF_EE"), amount(result, "LWF_ER")) == (0, 0, 75)
    run = calculate_run(FIRM, [person()], {"E1": MonthInput(unpaid_days="31")}, DEC)
    assert [d["total"] for d in dues(run)] == [100]


def test_state_deductions_come_before_advances():
    result = slip(person(), DEC, advances=(Advance("Advance", "50000", "50000"),))
    assert amount(result, "ADVANCE") == 10000 - 200 - 25


def test_nothing_without_a_state_or_registration():
    for firm in (Firm("F", 25), Firm("F", 25, state="Maharashtra")):
        result = slip(person(date_of_birth=date(1990, 1, 1)), DEC, firm)
        assert amount(result, "PT") == amount(result, "LWF_EE") == amount(result, "LWF_ER") == 0
    run = calculate_run(Firm("F", 25, state="Maharashtra"), [person()], {}, DEC)
    assert {"PT_REGISTRATION", "MH_LABOUR_WELFARE_REGISTRATION"} == {w.code for w in run.warnings}
    with pytest.raises(ValueError, match="State"):
        Firm("F", 25, state="Goa")


def test_dues_and_summary():
    run = calculate_run(FIRM, [person(), person(id="E2", gender="Female")], {}, DEC)
    assert [(d["name"], d["total"], d["due"]) for d in dues(run)] == [
        ("Profession Tax", 200, date(2027, 1, 15)),
        ("Labour Welfare Fund", 200, date(2027, 1, 14)),
    ]
    assert "Labour Welfare Fund, due by 14 January 2027" in summary_text(run)


def test_forms_follow_the_state():
    text = (Path(__file__).parent.parent / "sample" / "december-2026.json").read_text(encoding="utf-8")
    run = load_run(text)
    firm = Establishment("F", state="Maharashtra")
    wages = wage_register_html(run, firm, {})
    assert "(See rule 17 and rule 40(1)(ii))" in wages and '<th class="c">(34)</th>' in wages
    assert wages.count('<th class="c">(28)</th>') == 1
    assert "others (27) are Profession Tax" in wages
    assert "Sr. No." in wages and "Sl. No." not in wages
    assert "(See rule 40(1)(iii))" in attendance_register_html(run, firm, {})
    assert "(See rule 40(1)(i))" in employee_register_html(firm, [{}])
    slip_page = payslip_html(run, run.payslips[0], date(2026, 12, 31))
    assert "Maharashtra Wage Rules, 2026" in slip_page and "Labour Welfare Fund" in slip_page
    assert "Wages (Central) Rules" in payslip_html(
        calculate_run(Firm("F", 1), [person(epf_member=False)], {}, DEC), slip(person()), date(2026, 12, 31)
    )
    for s in run.payslips:
        row = wage_row(s)
        assert (
            row["epf"] + row["esic"] + row["advance"] + (row["tax"] or 0) + row["others"]
            == s.total_deductions
        )
