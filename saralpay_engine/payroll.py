"""Calculate payslips and a whole payroll run. Pure functions: nothing is saved here."""

import re
from collections.abc import Iterable, Mapping
from decimal import Decimal

from .epf import calculate_epf, firm_epf_charges
from .esic import employee_esic, esic_covered, firm_esic_charge
from .models import (
    MAHARASHTRA,
    Employee,
    EsicLeaver,
    Firm,
    Line,
    MonthInput,
    PayItem,
    PayrollRun,
    Payslip,
    PayWarning,
    Period,
    Treatment,
)
from .money import ZERO, inr, nearest_rupee, percent, to_paisa
from .rules import rule_days, rule_on
from .settlement import settle
from .state import FUND, profession_tax, welfare_fund
from .tax import check_run, salary_tax, taxable_pay
from .wages import statutory_wages


def calculate_payslip(firm: Firm, employee: Employee, month: MonthInput, period: Period) -> Payslip:
    start = max(period.start, employee.joined_on or period.start)
    end = min(period.end, employee.left_on or period.end)
    if start > end:
        raise ValueError(f"{employee.name} was not employed in {period.start:%B %Y}")
    service_days = (end - start).days + 1
    if month.unpaid_days > service_days:
        raise ValueError(
            f"{employee.name}: {month.unpaid_days} unpaid days, but only {service_days} in service"
        )
    paid_days = service_days - month.unpaid_days

    earned: list[PayItem] = []
    earnings: list[Line] = []
    for item in employee.salary:
        amount = to_paisa(item.amount * paid_days / period.days)
        earned.append(PayItem(item.name, amount, item.treatment))
        why = (
            "Full month's pay."
            if paid_days == period.days
            else f"{inr(item.amount)} × {paid_days}/{period.days} paid days."
        )
        earnings.append(Line("EARNING", item.name, amount, why, base=item.amount))

    in_epf = firm.epf_registered and employee.epf_member

    def employer_pf(wages: Decimal) -> Decimal:
        shares = calculate_epf(firm, employee, wages, period, start, end).employer
        return sum((line.amount for line in shares), ZERO)

    monthly = statutory_wages(employee.salary, period.end, employer_pf if in_epf else None)
    if month.overtime_hours:
        overtime = _overtime(firm, monthly.amount, month.overtime_hours)
        earnings.append(overtime)
        earned.append(PayItem(overtime.label, overtime.amount, Treatment.EXCLUDED))
    for item in month.extras:
        amount = to_paisa(item.amount)
        earnings.append(Line("EXTRA", item.name, amount, "Entered for this month."))
        earned.append(PayItem(item.name, amount, item.treatment))

    if tuple(earned) == tuple(employee.salary):
        wages = monthly  # a plain full month, the usual case
    else:
        wages = statutory_wages(earned, period.end, employer_pf if in_epf else None)
    # These are not wages, so they stay out of `earned`, which EPF, ESIC and Profession Tax use
    final, tax_free, final_notes = settle(firm, employee, month.settlement, monthly.amount, period)
    settled = bool(final) or any(n.code.startswith(("SETTLEMENT", "GRATUITY")) for n in final_notes)
    earnings.extend(final)
    deductions: list[Line] = []
    employer: list[Line] = []
    epf_wages = eps_wages = edli_wages = esic_wages = ZERO

    if in_epf and wages.amount > 0:
        epf = calculate_epf(firm, employee, wages.amount, period, start, end)
        deductions.append(epf.employee)
        employer.extend(epf.employer)
        epf_wages, eps_wages, edli_wages = epf.epf_wages, epf.eps_wages, epf.edli_wages

    covered = firm.esic_registered and esic_covered(employee, monthly.amount, period)
    if covered and wages.amount > 0:
        # Whole rupees, because ESIC recalculates contributions from the wages reported.
        esic_wages = nearest_rupee(wages.amount)
        deductions.append(employee_esic(esic_wages, monthly.amount, period))

    bonus = sum((i.amount for i in month.extras if i.treatment is Treatment.EXCLUDED), ZERO)
    pay = (wages.base or ZERO) - bonus
    tax, notes = profession_tax(firm, employee, pay, period)
    deductions.extend(tax)
    room = sum((i.amount for i in earned), ZERO) - sum((x.amount for x in deductions), ZERO)
    fund, fund_employer, fund_notes = welfare_fund(firm, employee, room, period)
    deductions.extend(fund)
    employer.extend(fund_employer)

    taxable = taxable_pay(earned) + sum((x.amount for x in final), ZERO) - tax_free
    leave = sum((x.amount for x in final if x.code == "LEAVE"), ZERO)
    room = sum((i.amount for i in earned), ZERO) + leave - sum((x.amount for x in deductions), ZERO)
    paid_tax = sum((x.amount for x in tax), ZERO)
    income_tax, tax_notes = salary_tax(firm, employee, month.tax, taxable, paid_tax, room, period)
    deductions.extend(income_tax)

    # For paying wages, the law also counts HRA, conveyance and overtime, but not bonus.
    recoveries, limited = _recover_advances(month, max(wages.amount, pay), deductions, period, settled)
    deductions.extend(recoveries)
    net = sum((x.amount for x in earnings), ZERO) - sum((x.amount for x in deductions), ZERO)
    if settled and month.settlement.paid_amount > net:
        message = (
            f"{inr(month.settlement.paid_amount)} was already paid, which is more than the {inr(net)} due."
        )
        final_notes.append(PayWarning("SETTLEMENT_OVERPAID", message))
    notes = [*notes, *fund_notes, *tax_notes, *limited, *final_notes]
    warnings = (*_check(firm, employee, monthly, covered, period, start, end), *notes)
    return Payslip(
        employee=employee,
        month=month,
        paid_days=paid_days,
        earnings=tuple(earnings),
        deductions=tuple(deductions),
        employer=tuple(employer),
        statutory_wages=wages,
        epf_wages=epf_wages,
        eps_wages=eps_wages,
        edli_wages=edli_wages,
        esic_wages=esic_wages,
        esic_covered=covered,
        warnings=warnings,
        settled=settled,
        tax_free=tax_free,
    )


def calculate_run(
    firm: Firm,
    employees: Iterable[Employee],
    months: Mapping[str, MonthInput],
    period: Period,
    esic_leavers: Iterable[EsicLeaver] = (),
) -> PayrollRun:
    """All or nothing: one bad record raises, so no partial run can be returned."""
    employees = tuple(employees)
    ids = [e.id for e in employees]
    if len(set(ids)) != len(ids):
        raise ValueError("Two employees have the same ID")
    unknown = set(months) - set(ids)
    if unknown:
        raise ValueError(f"Monthly entries for unknown employees: {', '.join(sorted(unknown))}")

    slips = tuple(calculate_payslip(firm, e, months.get(e.id, MonthInput()), period) for e in employees)
    charges = (
        *firm_epf_charges(
            sum((s.epf_wages for s in slips), ZERO), sum((s.edli_wages for s in slips), ZERO), period
        ),
        *firm_esic_charge(sum((s.esic_wages for s in slips), ZERO), period),
    )
    warnings = (*_check_firm(firm, period), *check_run(firm, employees, period))
    return PayrollRun(firm, period, slips, charges, warnings, tuple(esic_leavers))


def _overtime(firm: Firm, monthly_wages: Decimal, hours: Decimal) -> Line:
    basis = firm.overtime_days_per_month * firm.overtime_hours_per_day
    hourly = monthly_wages / basis
    return Line(
        "OVERTIME",
        "Overtime",
        to_paisa(hourly * firm.overtime_multiplier * hours),
        f"{hours} hours at {firm.overtime_multiplier} × {inr(hourly)}"
        f" ({inr(monthly_wages)} ÷ {firm.overtime_days_per_month} days"
        f" ÷ {firm.overtime_hours_per_day} hours).",
        monthly_wages,
        firm.overtime_multiplier,
    )


def _recover_advances(
    month: MonthInput, wages: Decimal, statutory: list[Line], period: Period, leaving: bool = False
) -> tuple[list[Line], list[PayWarning]]:
    rule = rule_on("wages", period.end)
    limit = rule.amount("deduction_limit")
    room = max(ZERO, to_paisa(wages * limit) - sum((line.amount for line in statutory), ZERO))
    lines, warnings = [], []
    for advance in month.advances:
        due = advance.outstanding if leaving else min(advance.instalment, advance.outstanding)
        taken = min(due, room)
        room -= taken
        if taken:
            left = advance.outstanding - taken
            lines.append(
                Line(
                    "ADVANCE",
                    advance.name,
                    taken,
                    f"{'Last recovery' if leaving else 'Instalment'} towards {inr(advance.outstanding)}."
                    f" {inr(left)} is left to recover.",
                    advance.outstanding,
                    rule_ids=(rule.id,),
                )
            )
        if taken < due:
            warnings.append(
                PayWarning(
                    "ADVANCE_LIMITED",
                    f"{advance.name}: recovered {inr(taken)} of {inr(due)}, because total deductions"
                    f" cannot exceed {percent(limit)} of wages."
                    f" {'Agree with them how to repay the rest.' if leaving else 'Carry the rest forward.'}",
                )
            )
    return lines, warnings


def _check(firm, employee, monthly: Line, covered, period, start, end) -> list[PayWarning]:
    found: list[PayWarning] = []

    def warn(code, message, blocking=False):
        found.append(PayWarning(code, message, blocking))

    counted = sum((i.amount for i in employee.salary if i.treatment is Treatment.WAGES), ZERO)
    if monthly.amount > counted:
        warn(
            "WAGE_STRUCTURE",
            f"Basic, DA and similar pay is {inr(counted)} a month, under half of the total that the law counts."
            f" Contributions use {inr(monthly.amount)}.",
        )
    if firm.epf_registered:
        ceiling = rule_on("epf", end).amount("ceiling")
        if employee.epf_member:
            if not re.fullmatch(r"[0-9]{12}", employee.uan):
                warn("UAN", "UAN is missing or is not 12 digits.", True)
            if employee.eps_member and not employee.date_of_birth:
                warn("DATE_OF_BIRTH", "Date of birth is missing, so pension age could not be checked.", True)
            if len(rule_days("epf", start, end)) > 1:
                warn(
                    "EPF_SPLIT_MONTH",
                    "The EPF ceiling changed this month and was applied day by day, as EPFO's FAQ shows."
                    " If this person joined EPF or the pension scheme on the day it changed, work it out by hand.",
                )
        elif monthly.amount <= ceiling:
            warn("EPF_NOT_MEMBER", f"Not an EPF member, but wages are within the {inr(ceiling)} ceiling.")
    if covered and not re.fullmatch(r"[0-9]{10}", employee.esic_number):
        warn("ESIC_NUMBER", "ESIC number is missing or is not 10 digits.", True)
    if (
        firm.esic_registered
        and not covered
        and period.month not in (4, 10)
        and employee.esic_covered_at_period_start is None
    ):
        warn(
            "ESIC_PERIOD",
            "Wages are above the ESIC ceiling. Record whether this person was covered when the"
            " contribution period began; if so, contributions continue until it ends.",
        )
    return found


def _check_firm(firm: Firm, period: Period) -> tuple[PayWarning, ...]:
    found = []
    checks = [("epf", "EPF", firm.epf_registered), ("esic", "ESIC", firm.esic_registered)]
    if firm.state == MAHARASHTRA:
        checks.append((FUND, "Labour Welfare Fund", firm.lwf_registered))
        if not firm.pt_registered:
            message = (
                "Employers must register for Profession Tax when anyone's pay is above the tax-free limit."
            )
            found.append(PayWarning("PT_REGISTRATION", message))
    for family, name, registered in checks:
        minimum = rule_on(family, period.end).values["min_headcount"]
        if not registered and firm.headcount >= minimum:
            found.append(
                PayWarning(
                    f"{family.upper()}_REGISTRATION",
                    f"{name} usually applies from {minimum} people, and the firm has {firm.headcount}.",
                )
            )
    return tuple(found)
