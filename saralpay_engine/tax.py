"""Income tax deducted from salary (TDS) under section 392 of the Income-tax Act, 2025.

The year's tax is estimated afresh every month, and what is left is spread evenly over the remaining months. So a
raise, a bonus or unpaid leave corrects itself. Employees are taken to be resident in India.
"""

from collections.abc import Iterable
from datetime import date
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

from .models import Employee, Firm, Line, PayItem, PayWarning, Period, TaxInput, Treatment
from .money import RUPEE, ZERO, age_on, inr, nearest_rupee, percent, to_paisa
from .rules import Rule, RuleNotFound, rule_on
from .state import profession_tax

FAMILY = "income_tax"


def tax_year(period: Period) -> tuple[date, date]:
    first = period.year if period.month >= 4 else period.year - 1
    return date(first, 4, 1), date(first + 1, 3, 31)


def tax_year_name(period: Period) -> str:
    first, last = tax_year(period)
    return f"{first.year}-{last:%y}"


def taxable_pay(items: Iterable[PayItem]) -> Decimal:
    """All pay is taxed except reimbursements. Exempt allowances are claimed by the employee."""
    return sum((i.amount for i in items if i.treatment is not Treatment.OUTSIDE), ZERO)


def nearest_ten(value: Decimal) -> Decimal:
    """Section 516: drop paise, then round to the nearest ten rupees."""
    return (value.quantize(RUPEE, ROUND_DOWN) / 10).quantize(RUPEE, ROUND_HALF_UP) * 10


def _slab_tax(slabs: list, income: Decimal) -> Decimal:
    tax, steps = ZERO, [(Decimal(above), Decimal(rate)) for above, rate in slabs]
    for i, (above, rate) in enumerate(steps):
        top = min(income, steps[i + 1][0]) if i + 1 < len(steps) else income
        tax += max(ZERO, top - above) * rate
    return tax


def annual_tax(rule: Rule, income: Decimal, old_regime: bool = False, age: int = 0) -> Decimal:
    """Tax for the year on a total income, after the rebate and with surcharge and cess."""
    terms = rule.values["old" if old_regime else "new"]
    slabs = terms["slabs"]
    if old_regime:
        slabs = slabs["80" if age >= 80 else "60" if age >= 60 else "0"]
    tax, limit = _slab_tax(slabs, income), Decimal(terms["rebate_up_to"])
    if income <= limit:
        tax -= min(tax, Decimal(terms["rebate_max"]))
    elif not old_regime:
        tax = min(tax, income - limit)

    below = ZERO  # the surcharge rate just under the threshold
    for above, rate in terms["surcharge"]:
        threshold = Decimal(above)
        if income <= threshold:
            break
        plain = _slab_tax(slabs, income)
        # Marginal relief: crossing a threshold never costs more than the income above it
        most = _slab_tax(slabs, threshold) * (1 + below) + income - threshold
        tax, below = min(plain * (1 + Decimal(rate)), most), Decimal(rate)
    return nearest_ten(tax * (1 + rule.amount("cess")))


def _later_months(employee: Employee, period: Period) -> list[tuple[Period, Decimal]]:
    """The rest of the tax year at the current salary, until the last working day if it is known."""
    last = min(employee.left_on or date.max, tax_year(period)[1])
    months, year, month = [], period.year, period.month
    while True:
        year, month = year + month // 12, month % 12 + 1
        later = Period(year, month)
        if later.start > last:
            return months
        days = (min(later.end, last) - later.start).days + 1
        months.append((later, to_paisa(taxable_pay(employee.salary) * days / later.days)))


def salary_tax(
    firm: Firm,
    employee: Employee,
    details: TaxInput,
    pay: Decimal,
    paid_tax: Decimal,
    room: Decimal,
    period: Period,
) -> tuple[list[Line], list[PayWarning]]:
    """pay is this month's taxable pay, paid_tax its Profession Tax, and room the pay left to deduct from."""
    if not firm.deduct_tds:
        return [], []
    try:
        rule = rule_on(FAMILY, period.end)
    except RuleNotFound:
        return [], []  # the whole run carries a warning
    monthly, year_end = taxable_pay(employee.salary), tax_year(period)[1]
    later = _later_months(employee, period)
    if details.full_year:
        salary, months = monthly * 12, 12
    else:
        known = details.earlier_pay + details.outside_pay + pay
        salary = known + sum((x for _, x in later), ZERO) + monthly * details.missing_months
        months = 1 + len(later)

    terms = rule.values["old" if details.old_regime else "new"]
    standard = min(Decimal(terms["standard_deduction"]), salary)
    income, parts = salary - standard, [f"the {inr(standard)} standard deduction"]
    if details.old_regime:
        # Profession Tax and claims reduce income only for those who opted out of section 202
        tax_on_work = details.earlier_profession_tax + paid_tax
        for when, amount in later:
            tax_on_work += sum((x.amount for x in profession_tax(firm, employee, amount, when)[0]), ZERO)
        income -= tax_on_work + details.claims
        if tax_on_work:
            parts.append(f"{inr(tax_on_work)} Profession Tax")
        if details.claims:
            parts.append(f"{inr(details.claims)} of accepted claims")
    income = nearest_ten(max(ZERO, income) + details.other_income)
    age = age_on(employee.date_of_birth, year_end) if employee.date_of_birth else 0
    tax = annual_tax(rule, income, details.old_regime, age)

    regime = "the old regime" if details.old_regime else "the default regime"
    also = f", with {inr(details.other_income)} of other income" if details.other_income else ""
    why = f"Estimated taxable income for {tax_year_name(period)} is {inr(income)}, after {' and '.join(parts)}{also}."
    if not tax:
        return [Line("TDS", "Income tax (TDS)", ZERO, f"{why} No tax is due on that in {regime}.", pay,
                     rule_ids=(rule.id,))], []  # fmt: skip

    warnings = []
    done = details.earlier_tax + details.outside_tax + details.other_tax
    amount = nearest_rupee(max(ZERO, tax - done) / months)
    why += f" The year's tax in {regime} is {inr(tax)}, with {percent(rule.amount('cess'))} cess."
    if done:
        why += f" {inr(done)} is already deducted."
    why += f" The rest is spread over {months} months." if months > 1 else " The rest is due this month."
    if details.missing_months:
        message = (
            f"Pay for {details.missing_months} earlier month{'s' if details.missing_months > 1 else ''} of this tax year"
            " is not final. Approve earlier pay runs first. For months before you used SaralPay, enter the pay and the"
            " tax deducted in Set up."
        )
        warnings.append(PayWarning("TDS_HISTORY", message, blocking=True))
    if not details.has_pan:
        least = nearest_rupee(pay * rule.amount("no_pan_rate"))
        if least > amount:
            amount = least
            why = f"PAN is missing, so {percent(rule.amount('no_pan_rate'))} of this month's pay is deducted."
        message = "PAN is missing. The law then requires at least 20% income tax. Enter the PAN in Set up."
        warnings.append(PayWarning("TDS_PAN", message))
    if amount > room:
        amount = max(ZERO, room.quantize(RUPEE, ROUND_DOWN))
        why += f" Only {inr(amount)} of pay is left this month."
        warnings.append(
            PayWarning(
                "TDS_LIMITED",
                "Too little pay to deduct all the income tax. Any later month of this tax year makes up the rest.",
            )
        )
    return [Line("TDS", "Income tax (TDS)", amount, why, pay, rule_ids=(rule.id,))], warnings


def check_run(firm: Firm, employees: Iterable[Employee], period: Period) -> list[PayWarning]:
    """Reasons the whole month's income tax may be wrong."""
    try:
        rule = rule_on(FAMILY, period.end)
    except RuleNotFound:
        if not firm.deduct_tds:
            return []
        return [PayWarning("TDS_YEAR", "Income tax is not calculated for months before April 2026.")]
    if not firm.deduct_tds:
        terms = rule.values["new"]
        limit = Decimal(terms["rebate_up_to"]) + Decimal(terms["standard_deduction"])
        names = [e.name for e in employees if taxable_pay(e.salary) * 12 > limit]
        if not names:
            return []
        message = f"Income tax (TDS) is turned off, but pay is high enough for it: {', '.join(names)}."
        return [PayWarning("TDS_OFF", message)]
    if (year := tax_year_name(period)) != rule.values["tax_year"]:
        message = f"Income tax rates for {year} are not recorded yet, so those for {rule.values['tax_year']} are used."
        return [PayWarning("TDS_YEAR", message)]
    return []
