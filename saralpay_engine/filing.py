"""EPF ECR and ESIC monthly contribution files, and a summary to check against the challans.

Nothing is sent anywhere. The user uploads the files on the EPFO and ESIC portals.
"""

import io
import re
from datetime import date
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

from .models import EsicLeaver, PayrollRun, Payslip
from .money import ZERO, inr, nearest_rupee
from .state import fund_due, fund_share, next_15th
from .tds import tds_due, tds_note

ECR_SEPARATOR = "#~#"

# Reason codes from the "Instructions & Reason Codes" sheet of ESIC's template.
ESIC_LEAVING_REASONS = {
    2: "Left service",
    3: "Retired",
    4: "Out of coverage",
    5: "Expired",
    6: "Non-implemented area",
    10: "Retrenchment",
}
ESIC_ZERO_DAY_REASONS = {
    1: "On leave",
    7: "Compliance by immediate employer",
    8: "Suspension of work",
    9: "Strike or lockout",
    11: "No work",
    12: "Does not belong to this employer",
    13: "Duplicate IP",
}
ESIC_HEADINGS = (
    "IP Number (10 Digits)",
    "IP Name (Only alphabets and space)",
    "No of Days for which wages paid/payable during the month",
    "Total Monthly Wages",
    "Reason Code for Zero workings days (numeric only; provide 0 for all other reasons)",
    "Last Working Day (Format DD/MM/YYYY or DD-MM-YYYY)",
)


class FilingError(ValueError):
    """The file would be wrong or rejected. Lists every problem, not just the first."""

    def __init__(self, filing: str, problems: list[str]):
        self.problems = problems
        super().__init__(f"{filing}: " + " ".join(problems))


def _amount(slip: Payslip, code: str) -> Decimal:
    return sum((x.amount for x in (*slip.deductions, *slip.employer) if x.code == code), ZERO)


def _whole(value: Decimal, rounding: str) -> int:
    return int(value.quantize(Decimal(1), rounding))


def _duplicates(numbers: list[str]) -> bool:
    return len(set(numbers)) != len(numbers)


def ecr_text(run: PayrollRun) -> str:
    """One line per EPF member, including members with no pay this month."""
    members = [s for s in run.payslips if run.firm.epf_registered and s.employee.epf_member]
    problems = [
        f"{s.employee.name}: {w.message}"
        for s in members
        for w in s.warnings
        if w.blocking and w.code in ("UAN", "DATE_OF_BIRTH")
    ]
    lines = []
    for slip in members:
        name = " ".join(slip.employee.name.split())
        if not re.fullmatch(r"[A-Za-z][A-Za-z .']{0,84}", name):
            problems.append(f"{name}: enter the name in English letters, as it appears on the UAN.")
        fields = (
            slip.employee.uan,
            name.upper(),
            nearest_rupee(slip.statutory_wages.base),  # leaves out reimbursements
            slip.epf_wages,
            slip.eps_wages,
            slip.edli_wages,
            _amount(slip, "EPF_EE"),
            _amount(slip, "EPS_ER"),
            _amount(slip, "EPF_ER"),
            _whole(slip.month.unpaid_days, ROUND_FLOOR),
            0,  # refund of advances: money returned to EPFO, not salary advances
        )
        lines.append(ECR_SEPARATOR.join(str(f) for f in fields))
    if not members:
        problems.append("there are no EPF members in this payroll.")
    if not problems and _duplicates([s.employee.uan for s in members]):
        problems.append("two employees have the same UAN.")
    if problems:
        raise FilingError("EPF ECR", problems)
    return "\r\n".join(lines)


def _esic_name(name: str) -> str:
    return " ".join(re.sub(r"[.'\-]", " ", name).split())


def check_leaver(leaver: EsicLeaver, run: PayrollRun) -> list[str]:
    problems = []
    if not re.fullmatch(r"[0-9]{10}", leaver.esic_number):
        problems.append(f"{leaver.name}: ESIC number is missing or is not 10 digits.")
    if not leaver.reason:
        problems.append(f"{leaver.name}: choose why they left, for ESIC.")
    elif leaver.reason not in ESIC_LEAVING_REASONS:
        problems.append(f"{leaver.name}: reason {leaver.reason} is not a leaving reason.")
    if leaver.reason == 4 and run.period.month not in (4, 10):
        problems.append(f"{leaver.name}: out of coverage can be reported only for April or October.")
    if leaver.last_day >= run.period.start:
        problems.append(f"{leaver.name}: was still employed this month, so report the exit next month.")
    return problems


def esic_rows(run: PayrollRun) -> list[tuple[str, ...]]:
    """Rows for the ESIC template. Every insured person linked to the firm must be listed."""
    slips = [s for s in run.payslips if s.esic_covered]
    problems = [
        f"{s.employee.name}: {w.message}"
        for s in slips
        for w in s.warnings
        if w.blocking and w.code == "ESIC_NUMBER"
    ]
    rows = []
    for slip in slips:
        days, reason = _whole(slip.paid_days, ROUND_CEILING), 0
        if days == 0:
            reason = slip.month.esic_zero_days_reason
            if reason not in ESIC_ZERO_DAY_REASONS:
                problems.append(f"{slip.employee.name}: has no paid days, so choose an ESIC reason code.")
        rows.append(
            (slip.employee.esic_number, _esic_name(slip.employee.name), str(days), str(slip.esic_wages),
             str(reason), "")
        )  # fmt: skip
    for leaver in run.esic_leavers:
        problems.extend(check_leaver(leaver, run))
        rows.append(
            (leaver.esic_number, _esic_name(leaver.name), "0", "0", str(leaver.reason),
             f"{leaver.last_day:%d/%m/%Y}")
        )  # fmt: skip
    problems.extend(
        f"{row[1]}: ESIC accepts only English letters and spaces in names."
        for row in rows
        if not re.fullmatch(r"[A-Za-z ]+", row[1])
    )
    if not rows:
        problems.append("there is nobody covered by ESIC in this payroll.")
    if not problems and _duplicates([row[0] for row in rows]):
        problems.append("the same ESIC number appears twice.")
    if problems:
        raise FilingError("ESIC file", problems)
    return rows


def esic_xls(run: PayrollRun) -> bytes:
    """The portal needs an Excel 97-2003 file with every cell stored as text."""
    import xlwt

    book = xlwt.Workbook(encoding="utf-8")
    sheet = book.add_sheet("Sheet1")
    text = xlwt.easyxf(num_format_str="@")
    for r, row in enumerate((ESIC_HEADINGS, *esic_rows(run))):
        for c, value in enumerate(row):
            sheet.write(r, c, value, text)
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def filing_problems(run: PayrollRun) -> list[str]:
    """Everything that would stop a filing file from being written."""
    problems = []
    for registered, filing, build in (
        (run.firm.epf_registered, "EPF ECR", ecr_text),
        (run.firm.esic_registered, "ESIC file", esic_rows),
    ):
        if registered:
            try:
                build(run)
            except FilingError as error:
                problems += [f"{filing}: {problem}" for problem in error.problems]
    return problems


def due_date(run: PayrollRun) -> date:
    """EPF, ESIC and monthly Profession Tax are all due by the 15th of the next month."""
    return next_15th(run.period)


def dues(run: PayrollRun) -> list[dict]:
    """What the firm must pay, where and by when. Groups with nothing to pay are left out."""
    charges = {c.code: c.amount for c in run.firm_charges}

    def total(code):
        return sum((_amount(s, code) for s in run.payslips), ZERO)

    groups = [
        ("EPF", due_date(run), "", [
            ("EPF, employees and employer (A/c 1)", total("EPF_EE") + total("EPF_ER")),
            ("Admin charges (A/c 2)", charges.get("EPF_ADMIN", ZERO)),
            ("Pension (A/c 10)", total("EPS_ER")),
            ("EDLI (A/c 21)", charges.get("EDLI", ZERO)),
        ]),
        ("ESIC", due_date(run), "", [
            ("ESIC, employees", total("ESIC_EE")),
            ("ESIC, employer", charges.get("ESIC_ER", ZERO)),
        ]),
        ("Income tax (TDS)", tds_due(run.period), tds_note(run.period), [
            ("Income tax deducted, section code 1002", total("TDS")),
        ]),
        ("Profession Tax", due_date(run), "Firms allowed to file once a year pay by 15 March instead.", [
            ("Profession Tax, employees", total("PT")),
        ]),
        ("Labour Welfare Fund", fund_due(run.period), "Form A-1 follows by the end of that month.", [
            # Everyone counted owes a share, even where pay was too low to deduct it
            ("Labour Welfare Fund, employees", fund_share(run)),
            ("Labour Welfare Fund, employer", total("LWF_ER")),
        ]),
    ]  # fmt: skip
    return [
        {"name": name, "due": due, "note": note, "rows": rows, "total": amount}
        for name, due, note, rows in groups
        if (amount := sum((x for _, x in rows), ZERO))
    ]


def summary_text(run: PayrollRun) -> str:
    """Totals to compare with the challans the portals generate."""
    out = [
        run.firm.name,
        f"Contributions for {run.period.start:%B %Y}",
        "Compare these totals with each portal's challan before paying.",
    ]
    for group in dues(run):
        out += ["", f"{group['name']}, due by {group['due']:%d %B %Y}"]
        rows = [*group["rows"], (f"{group['name']} total", group["total"])]
        out += [f"{label:<40}{inr(amount):>14}" for label, amount in rows]
        out += [group["note"]] if group["note"] else []
    return "\n".join(out) + "\n"
