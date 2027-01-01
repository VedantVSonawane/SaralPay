"""EPF, EPS and the firm-level EDLI and admin charges."""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from .models import Employee, Firm, Line, Period
from .money import ZERO, inr, nearest_rupee, percent
from .rules import Rule, rule_days, rule_on


@dataclass(frozen=True)
class EpfResult:
    employee: Line
    employer: tuple[Line, ...]
    epf_wages: Decimal
    eps_wages: Decimal
    edli_wages: Decimal


def _birthday(born: date, age: int) -> date:
    try:
        return born.replace(year=born.year + age)
    except ValueError:  # 29 February in a non-leap year
        return date(born.year + age, 3, 1)


def _capped(wages: Decimal, spans: list[tuple[Rule, int]], total_days: int) -> Decimal:
    """Cap wages under each ceiling for the days it was in force, in whole rupees.

    Each ceiling is applied separately. Averaging the ceilings first would be wrong
    for wages that fall between the old and the new one.
    """
    weighted = sum((min(wages, rule.amount("ceiling")) * days for rule, days in spans), ZERO)
    return nearest_rupee(weighted / total_days)


def _explain_cap(wages: Decimal, spans: list[tuple[Rule, int]], total_days: int) -> str:
    if len(spans) == 1:
        ceiling = spans[0][0].amount("ceiling")
        if wages > ceiling:
            return f"Wages of {inr(wages)} are capped at the {inr(ceiling)} ceiling."
        return f"Wages of {inr(wages)} are within the {inr(ceiling)} ceiling."
    parts = " + ".join(
        f"{inr(min(wages, rule.amount('ceiling')))} × {days}/{total_days} days" for rule, days in spans
    )
    return f"The wage ceiling changed during the month: {parts}."


def calculate_epf(
    firm: Firm, employee: Employee, wages: Decimal, period: Period, start: date, end: date
) -> EpfResult:
    """start and end are the employee's first and last day in service this month."""
    spans = rule_days("epf", start, end)
    days = (end - start).days + 1
    latest = spans[-1][0]
    if firm.epf_rate not in {Decimal(rate) for rate in latest.values["allowed_rates"]}:
        raise ValueError(f"EPF rate {percent(firm.epf_rate)} is not allowed by rule {latest.id}")
    ids = tuple(rule.id for rule, _ in spans)

    capped = _capped(wages, spans, days)
    if employee.epf_on_actual_wages:
        epf_wages = nearest_rupee(wages)
        reason = f"Contribution is on actual wages of {inr(wages)}, by choice."
    else:
        epf_wages = capped
        reason = _explain_cap(wages, spans, days)

    share = nearest_rupee(epf_wages * firm.epf_rate)
    employee_line = Line(
        "EPF_EE",
        "EPF (employee)",
        share,
        f"{reason} {percent(firm.epf_rate)} of {inr(epf_wages)}, to the nearest rupee.",
        epf_wages,
        firm.epf_rate,
        ids,
    )

    # Pension stops at 58; from then the full employer share goes to EPF.
    eps_wages = ZERO
    if employee.eps_member:
        eps_end = end
        if employee.date_of_birth:
            turns = _birthday(employee.date_of_birth, latest.values["eps_end_age"])
            eps_end = min(end, turns - timedelta(days=1))
        if eps_end >= start:
            eps_wages = _capped(wages, rule_days("epf", start, eps_end), days)
    eps_rate = latest.amount("eps_rate")
    eps = min(share, nearest_rupee(eps_wages * eps_rate))
    return EpfResult(
        employee=employee_line,
        employer=(
            Line(
                "EPS_ER",
                "Pension (employer)",
                eps,
                f"{percent(eps_rate)} of pension wages {inr(eps_wages)}, to the nearest rupee."
                if eps_wages
                else "No pension share: not a pension member, or aged 58 or over.",
                eps_wages,
                eps_rate,
                ids,
            ),
            Line(
                "EPF_ER",
                "EPF (employer)",
                share - eps,
                f"Employer share of {inr(share)} less pension of {inr(eps)}.",
                epf_wages,
                firm.epf_rate,
                ids,
            ),
        ),
        epf_wages=epf_wages,
        eps_wages=eps_wages,
        edli_wages=capped,
    )


def firm_epf_charges(epf_wages: Decimal, edli_wages: Decimal, period: Period) -> tuple[Line, ...]:
    if epf_wages <= 0:
        return ()
    rule = rule_on("epf", period.end)
    edli_rate, admin_rate = rule.amount("edli_rate"), rule.amount("admin_rate")
    minimum = rule.amount("admin_minimum")
    admin = nearest_rupee(epf_wages * admin_rate)
    return (
        Line(
            "EDLI",
            "EDLI insurance (employer)",
            nearest_rupee(edli_wages * edli_rate),
            f"{percent(edli_rate)} of the firm's total EDLI wages {inr(edli_wages)}.",
            edli_wages,
            edli_rate,
            (rule.id,),
        ),
        Line(
            "EPF_ADMIN",
            "EPF admin charges (employer)",
            max(minimum, admin),
            f"{percent(admin_rate)} of the firm's total EPF wages {inr(epf_wages)} is {inr(admin)}."
            + (f" The monthly minimum of {inr(minimum)} applies." if admin < minimum else ""),
            epf_wages,
            admin_rate,
            (rule.id,),
        ),
    )
