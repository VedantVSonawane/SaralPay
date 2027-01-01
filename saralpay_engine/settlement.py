"""Final settlement in the month of someone's last working day: unused leave, gratuity and when each is due.

Notice pay, retrenchment compensation and the year's statutory bonus are not worked out here.
"""

from datetime import date, timedelta
from decimal import Decimal
from html import escape

from .models import (
    Employee,
    Firm,
    Line,
    PayrollRun,
    Payslip,
    PayWarning,
    Period,
    Settlement,
    Treatment,
)
from .money import ZERO, inr, nearest_rupee
from .payslip import STYLE, _row, _why
from .rules import rule_on

RESIGNED, RETIRED, DISMISSED, RETRENCHED = "Resigned", "Retired", "Dismissed", "Retrenched"
FIXED_TERM, DISABLED, DIED = "Left a fixed-term contract", "Disabled", "Died"
REASONS = (RESIGNED, RETIRED, DISMISSED, RETRENCHED, FIXED_TERM, DISABLED, DIED)


def leaves_in(employee: Employee, period: Period) -> bool:
    return bool(employee.left_on and period.start <= employee.left_on <= period.end)


def _add_months(day: date, months: int) -> date:
    """The same day of a later month, or the 1st of the next if that month is too short."""
    year, month = day.year + (day.month - 1 + months) // 12, (day.month - 1 + months) % 12 + 1
    try:
        return day.replace(year=year, month=month)
    except ValueError:
        return date(year + month // 12, month % 12 + 1, 1)


def service(joined_on: date, left_on: date) -> tuple[int, int, bool]:
    """Completed years, the days after them, and whether those days are more than six months."""
    end = left_on + timedelta(days=1)  # the last day is worked
    years = end.year - joined_on.year
    if _add_months(joined_on, years * 12) > end:
        years -= 1
    last = _add_months(joined_on, years * 12)
    return years, (end - last).days, _add_months(joined_on, years * 12 + 6) < end


def _service_text(years: int, days: int) -> str:
    return f"{years} year{'' if years == 1 else 's'} and {days} day{'' if days == 1 else 's'}"


def gratuity(
    firm: Firm, employee: Employee, reason: str, monthly: Decimal, period: Period
) -> tuple[list[Line], list[PayWarning]]:
    """monthly is the full month's statutory wages last drawn."""
    rule = rule_on("gratuity", period.end)
    if not firm.gratuity_applies:
        if firm.headcount < rule.values["min_headcount"]:
            return [], []
        message = (
            f"Gratuity is turned off in Set up, but it applies from {rule.values['min_headcount']} people."
        )
        return [], [PayWarning("GRATUITY_OFF", message)]
    if not employee.joined_on:
        message = "Enter the joining date in Set up, so that gratuity can be worked out."
        return [], [PayWarning("GRATUITY_JOINED", message, blocking=True)]

    def line(amount, why):
        return [Line("GRATUITY", "Gratuity", amount, why, monthly, rule_ids=(rule.id,))]

    years, days, over_six_months = service(employee.joined_on, employee.left_on)
    worked = f"Service was {_service_text(years, days)}"
    needed = {FIXED_TERM: rule.values["fixed_term_years"], DISABLED: 0, DIED: 0}.get(
        reason, rule.values["min_years"]
    )
    if years < needed:
        warnings = []
        if years == needed - 1 and needed > 1 and days >= 240:
            message = (
                "Service is just under five years. Some courts have allowed gratuity after 4 years and 240 days."
                " It is not included here, so ask an accountant or lawyer."
            )
            warnings.append(PayWarning("GRATUITY_NEAR", message))
        return line(ZERO, f"{worked}. Gratuity needs {needed} year{'s' if needed > 1 else ''}."), warnings

    if reason in (FIXED_TERM, DIED):  # the law says pro rata, without rounding to whole years
        last = _add_months(employee.joined_on, years * 12)
        counted = years + Decimal(days) / (_add_months(employee.joined_on, years * 12 + 12) - last).days
        how = "counted to the day"
    else:
        counted = Decimal(years + over_six_months)
        how = f"counted as {counted} year{'' if counted == 1 else 's'}"
    per_year, per_month = rule.amount("days_per_year"), rule.amount("days_per_month")
    amount = nearest_rupee(monthly * per_year / per_month * counted)
    why = f"{worked}, {how}. Last monthly wages of {inr(monthly)} × {per_year}/{per_month} for each year."
    if amount > (ceiling := rule.amount("ceiling")):
        amount = ceiling
        why += f" The most payable by law is {inr(ceiling)}."
    warnings = []
    if reason == DISMISSED:
        message = "Gratuity can be reduced or refused only for some kinds of misconduct. The full amount is included."
        warnings.append(PayWarning("GRATUITY_DISMISSED", message))
    return line(amount, why), warnings


def leave_pay(
    employee: Employee, settled: Settlement, monthly: Decimal, period: Period
) -> tuple[list[Line], Decimal]:
    """Pay for unused leave, and the part of it that is free of income tax under section 19(1), serial number 14."""
    if not settled.leave_days:
        return [], ZERO
    rule = rule_on("leave", period.end)
    divisor = rule.amount("days_per_month")
    amount = nearest_rupee(monthly / divisor * settled.leave_days)
    why = f"{settled.leave_days} days of unused leave at {inr(monthly)} ÷ {divisor} a day."
    line = Line("LEAVE", "Unused leave", amount, why, monthly, rule_ids=(rule.id,))

    # For this exemption, salary is basic and DA only
    salary = sum((i.amount for i in employee.salary if i.treatment is Treatment.WAGES), ZERO)
    years = service(employee.joined_on, employee.left_on)[0] if employee.joined_on else 0
    days = min(settled.leave_days, Decimal(30 * years))
    free = min(amount, nearest_rupee(salary * days / 30), salary * 10, rule.amount("tax_free_ceiling"))
    return [line], free


def settle(
    firm: Firm, employee: Employee, settled: Settlement | None, monthly: Decimal, period: Period
) -> tuple[list[Line], Decimal, list[PayWarning]]:
    """Lines to add to the last month's pay, how much of them is tax-free, and warnings."""
    if settled is None or not leaves_in(employee, period):
        return [], ZERO, []
    if settled.reason and settled.reason not in REASONS:
        raise ValueError(f"{employee.name}: unknown reason for leaving")
    if not settled.reason:
        message = "Choose why they left on the Final settlement page. Gratuity depends on it."
        return [], ZERO, [PayWarning("SETTLEMENT_REASON", message, blocking=True)]

    leave, free = leave_pay(employee, settled, monthly, period)
    grant, warnings = gratuity(firm, employee, settled.reason, monthly, period)
    lines = [*leave, *grant]
    free += sum((x.amount for x in grant), ZERO)
    if not leave:
        message = (
            "No unused leave is entered. Earned leave that was not taken must be paid when someone leaves."
        )
        warnings.append(PayWarning("SETTLEMENT_LEAVE", message))
    if settled.paid_amount and not settled.paid_on:
        message = "Enter the day the settlement was paid, on the Final settlement page."
        warnings.append(PayWarning("SETTLEMENT_PAID_ON", message, blocking=True))
    if settled.reason == RETRENCHED:
        message = "Retrenchment also needs a month's notice or pay, and compensation. Add these yourself."
        warnings.append(PayWarning("SETTLEMENT_RETRENCHED", message))
    if settled.reason == DIED:
        free = sum((x.amount for x in lines), ZERO)
        message = (
            "Pay the nominee or legal heirs. No income tax is taken from the leave and gratuity. Ask an accountant"
            " to confirm this."
        )
        warnings.append(PayWarning("SETTLEMENT_DIED", message))
    return lines, free, warnings


def _working_days_after(day: date, count: int) -> date:
    """Sundays are skipped. Public holidays are not known."""
    while count:
        day += timedelta(days=1)
        count -= day.weekday() != 6
    return day


def deadlines(left_on: date, reason: str) -> dict[str, date]:
    """Last day to pay wages, unused leave and gratuity."""
    soon = _working_days_after(left_on, 2)
    if reason in (RETIRED, DISABLED, DIED):
        following = _add_months(left_on.replace(day=1), 1)
        # Two months for leave after retirement or death. Disability is not named, so the shorter time is used
        leave = soon if reason == DISABLED else _add_months(left_on, 2)
        return {"wages": following.replace(day=7), "leave": leave, "gratuity": left_on + timedelta(days=30)}
    return {"wages": soon, "leave": soon, "gratuity": left_on + timedelta(days=30)}


def settlement_html(run: PayrollRun, slip: Payslip, issued_on: date, draft: bool) -> str:
    """A statement for the employee to check and sign. No form is prescribed for it."""
    person, settled, period = slip.employee, slip.month.settlement, run.period
    due = deadlines(person.left_on, settled.reason)
    has = {x.code for x in slip.earnings if x.amount}
    served = _service_text(*service(person.joined_on, person.left_on)[:2]) if person.joined_on else ""
    facts = [
        ("Employee", f"{person.name} ({person.id})"),
        ("Designation", person.designation),
        ("Joined on", f"{person.joined_on:%d %b %Y}" if person.joined_on else ""),
        ("Last working day", f"{person.left_on:%d %b %Y}"),
        ("Service", served),
        ("Reason for leaving", settled.reason),
        ("Wages to be paid by", f"{due['wages']:%d %b %Y}"),
        *([("Unused leave to be paid by", f"{due['leave']:%d %b %Y}")] if "LEAVE" in has else []),
        *([("Gratuity to be paid by", f"{due['gratuity']:%d %b %Y}")] if "GRATUITY" in has else []),
    ]
    totals = [
        ("Total payable", inr(slip.gross), ""),
        ("Total deducted", inr(slip.total_deductions), ""),
        ("Net settlement", inr(slip.net), "net"),
    ]
    if settled.paid_amount:
        when = f" on {settled.paid_on:%d %b %Y}" if settled.paid_on else ""
        totals += [
            (f"Already paid{when}", inr(settled.paid_amount), ""),
            ("Still to pay", inr(slip.net - settled.paid_amount), "net"),
        ]
    tables = "".join(
        f"<h2>{title}</h2><table>{''.join(_why(x) for x in lines)}</table>"
        for title, lines in (
            (f"Payable, including wages for {period.start:%B %Y}", slip.earnings),
            ("Deducted", slip.deductions),
        )
        if lines
    )
    mark = "<p><strong>Draft. Amounts can change until the pay run is approved.</strong></p>" if draft else ""
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Final settlement, {escape(person.name)}</title><style>{STYLE}
.sign{{display:flex;justify-content:space-between;gap:32px;margin-top:56px}}.sign p{{border-top:1px solid;flex:1}}
</style></head>
<body><main><header><div><h1>{escape(run.firm.name)}</h1><p>{escape(run.firm.address)}</p></div>
<div class="right"><h1>Final settlement</h1><p>Issued {issued_on:%d %b %Y}</p></div></header>{mark}
<table>{"".join(_row(*x) for x in facts)}</table>{tables}
<h2>Settlement</h2><table>{"".join(_row(*x) for x in totals)}</table>
<p class="why">Notice pay, retrenchment compensation and statutory bonus for the year are not worked out here.
Dates skip Sundays but not public holidays.</p>
<div class="sign"><p>For the employer</p><p>Employee, on receiving payment</p></div></main></body></html>
"""
