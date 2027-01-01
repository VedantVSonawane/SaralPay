"""ESIC coverage and contributions."""

from decimal import Decimal

from .models import Employee, Line, Period
from .money import ZERO, inr, next_rupee, percent
from .rules import rule_on


def esic_covered(employee: Employee, monthly_wages: Decimal, period: Period) -> bool:
    """Coverage uses the full monthly rate, so unpaid leave cannot bring someone in.

    Someone covered when the contribution period began (1 April or 1 October)
    stays covered until it ends, even after a raise above the ceiling.
    """
    rule = rule_on("esic", period.start)
    ceiling = rule.amount("ceiling_disability" if employee.has_disability else "ceiling")
    if monthly_wages <= ceiling:
        return True
    return period.month not in (4, 10) and employee.esic_covered_at_period_start is True


def employee_esic(wages: Decimal, monthly_wages: Decimal, period: Period) -> Line:
    """The low-wage test uses the full month's wages over 26 days, whatever was actually worked."""
    rule = rule_on("esic", period.start)
    rate, exempt = rule.amount("employee_rate"), rule.amount("exempt_daily_wage")
    if monthly_wages / rule.values["daily_wage_divisor"] <= exempt:
        amount = ZERO
        why = f"Average daily wage is {inr(exempt)} or less, so only the employer contributes."
    else:
        amount = next_rupee(wages * rate)
        why = f"{percent(rate)} of ESIC wages {inr(wages)}, rounded up to the next rupee."
    return Line("ESIC_EE", "ESIC (employee)", amount, why, wages, rate, (rule.id,))


def firm_esic_charge(total_wages: Decimal, period: Period) -> tuple[Line, ...]:
    if total_wages <= 0:
        return ()
    rule = rule_on("esic", period.start)
    rate = rule.amount("employer_rate")
    return (
        Line(
            "ESIC_ER",
            "ESIC (employer)",
            next_rupee(total_wages * rate),
            f"{percent(rate)} of the firm's total ESIC wages {inr(total_wages)}, rounded up.",
            total_wages,
            rate,
            (rule.id,),
        ),
    )
