"""State deductions: Maharashtra's Profession Tax and Labour Welfare Fund."""

from datetime import date
from decimal import Decimal

from .models import MAHARASHTRA, Employee, Firm, Line, PayrollRun, PayWarning, Period
from .money import ZERO, age_on, inr
from .rules import Rule, rule_on

TAX, FUND = "mh_profession_tax", "mh_labour_welfare"


def _tax(rule: Rule, slab: str, pay: Decimal, month: int) -> tuple[Decimal, str]:
    found = None
    for above, rate in rule.values[slab]:
        if pay > Decimal(above):
            found = (above, rate)
    if not found:
        return ZERO, ""
    above, rate = found
    amount = Decimal(rate)
    why = f"Pay of {inr(pay)} is above {inr(Decimal(above))}, so the tax is {inr(amount)}."
    if rate == rule.values["top_rate"]:
        february = rule.amount("february")
        why = f"{why[:-1]} a month, and {inr(february)} in February."
        amount = february if month == 2 else amount
    return amount, why


def profession_tax(
    firm: Firm, employee: Employee, pay: Decimal, period: Period
) -> tuple[list[Line], list[PayWarning]]:
    """pay is the month's pay, leaving out bonus and reimbursements."""
    if firm.state != MAHARASHTRA or not firm.pt_registered or pay <= 0 or employee.pt_exempt:
        return [], []
    rule = rule_on(TAX, period.end)
    born = employee.date_of_birth
    if born and age_on(born, period.end) >= rule.values["exempt_age"]:
        return [], []
    slab = "women" if employee.gender == "Female" else "men"
    amount, why = _tax(rule, slab, pay, period.month)
    warnings = []
    if employee.gender not in ("Female", "Male") and amount != _tax(rule, "women", pay, period.month)[0]:
        if employee.gender:
            message = (
                "Profession Tax law gives rates only for men and women. The men's rate is used; check it."
            )
        else:
            message = "Gender is missing, and the Profession Tax rate depends on it. Enter it in Set up."
        warnings.append(PayWarning("PT_GENDER", message, blocking=not employee.gender))
    if not amount:
        return [], warnings
    return [Line("PT", "Profession Tax", amount, why, pay, rule_ids=(rule.id,))], warnings


def welfare_fund(
    firm: Firm, employee: Employee, room: Decimal, period: Period
) -> tuple[list[Line], list[Line], list[PayWarning]]:
    """Due for everyone on the register on 30 June and 31 December. room is the pay left to deduct from."""
    if firm.state != MAHARASHTRA or not firm.lwf_registered or employee.lwf_excluded:
        return [], [], []
    rule = rule_on(FUND, period.end)
    if period.month not in rule.values["months"] or (employee.left_on and employee.left_on < period.end):
        return [], [], []
    share, ids = rule.amount("employee"), (rule.id,)
    day = f"on the register on {period.end:%d %B}"
    employer = [
        Line("LWF_ER", "Labour Welfare Fund (employer)", rule.amount("employer"),
             f"Three times the employee's {inr(share)}, for everyone {day}.", rule_ids=ids)
    ]  # fmt: skip
    if room < share:
        message = f"Too little pay to deduct the {inr(share)} Labour Welfare Fund share. The firm must still pay it."
        return [], employer, [PayWarning("LWF_NOT_DEDUCTED", message)]
    why = f"{inr(share)} every six months, for everyone {day}."
    return [Line("LWF_EE", "Labour Welfare Fund (employee)", share, why, rule_ids=ids)], employer, []


def fund_share(run: PayrollRun) -> Decimal:
    """Employees' shares to pay over, one for each person the firm contributes for."""
    counted = sum(1 for s in run.payslips if any(x.code == "LWF_ER" for x in s.employer))
    return rule_on(FUND, run.period.end).amount("employee") * counted if counted else ZERO


def next_15th(period: Period) -> date:
    return date(period.year + period.month // 12, period.month % 12 + 1, 15)


def fund_due(period: Period) -> date:
    """Payable before the 15th of July or January."""
    return next_15th(period).replace(day=14)
