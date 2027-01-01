"""Employee, wage and attendance registers: Form I, Form IV and Form IX.

The national and Maharashtra forms share the same fields. They differ in the rule cited and, in Form IV, in the
numbers after Net Payment. Read from the gazettes: Wages (Central) Rules, 2026, rule 51 (8 May 2026), and
Maharashtra Wage Rules, 2026, rule 40 (5 November 2026). Anything not recorded is left blank to be filled in by
hand, never guessed.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from html import escape

from .attendance import MARKS, Day, summarise
from .models import MAHARASHTRA, Head, PayrollRun, Payslip
from .money import ZERO

STYLE = """
body{font:12px/1.35 system-ui,"Segoe UI",sans-serif;color:#1e293b;margin:0;padding:16px;background:#fff}
h1{font-size:16px;text-align:center;margin:0}.rule{text-align:center;margin:0 0 10px}
table{border-collapse:collapse;width:100%;margin:0 0 10px}th,td{border:1px solid #64748b;padding:3px 4px;
text-align:left;overflow-wrap:break-word}th{font-weight:600;background:#f1f5f9}
.n{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}.c{text-align:center}.draft{color:#b91c1c;font-weight:700}
.firm th{width:45%;font-weight:400}.box{height:70px}section{break-after:page}section:last-child{break-after:auto}
.person{break-inside:avoid;margin-bottom:14px}.days{table-layout:fixed}.days th:first-child{width:62px}.days th,.days td{text-align:center;padding:2px 1px;font-size:10px}
.scroll{overflow-x:auto}
@media print{body{padding:0;font-size:10px}.scroll{overflow:visible}.wide th,.wide td{font-size:8px;padding:2px}
section th,section td{padding:2px 4px;line-height:1.25}section .box{height:48px}section p{margin:4px 0}
tr{break-inside:avoid}thead{display:table-header-group}th{background:none}}
"""


RULES = {
    "": {
        "FORM I": "(See clause (i) of sub-rule (1) of rule 51)",
        "FORM IV": "(See clause (ii) of sub-rule (1) of rule 51)",
        "FORM IX": "(See clause (iii) of sub-rule (1) of rule 51)",
    },
    MAHARASHTRA: {
        "FORM I": "(See rule 40(1)(i))",
        "FORM IV": "(See rule 17 and rule 40(1)(ii))",
        "FORM IX": "(See rule 40(1)(iii))",
    },
}


@dataclass(frozen=True)
class Establishment:
    name: str
    employer: str = ""
    owner: str = ""
    pan_tan: str = ""
    lin: str = ""
    state: str = ""


# Form I, fields 1 to 36 in order, with the key used in each person's record
EMPLOYEE_FIELDS = (
    ("Employee Code", "id"),
    ("Name", "name"),
    ("Surname", "surname"),
    ("Gender", "gender"),
    ("Father's/Mother's/Spouse Name", "family_name"),
    ("Date of Birth", "date_of_birth"),
    ("Place of Birth", "place_of_birth"),
    ("Nationality", "nationality"),
    ("Education Level", "education"),
    ("Date of Joining", "joined_on"),
    ("Designation", "designation"),
    ("Category (HS/S/SS/US)*", "category"),
    ("Type of Employment (P/T/FT/T/B)**", "employment_type"),
    ("Details of Posting", "posting"),
    ("Pay", "pay"),
    ("Promotion", "promotion"),
    ("Mobile Number", "mobile"),
    ("Universal Account Number (UAN)", "uan"),
    ("PAN", "pan"),
    ("Nominee (To be filled on the basis of Nomination form)", "nominee"),
    ("Details of Family", "family_details"),
    ("EPS/NPS", "pension"),
    ("ESIC IP No.", "esic_number"),
    ("AADHAAR NO.", "aadhaar"),
    ("Bank A/c Number", "bank_account"),
    ("Bank", "bank_name"),
    ("Branch (IFSC)", "ifsc"),
    ("Present Address", "present_address"),
    ("Permanent Address", "permanent_address"),
    ("Service Book No.", "service_book"),
    ("Date of Exit", "left_on"),
    ("Reason for Exit", "exit_reason"),
    ("Mark of Identification", "identification_mark"),
    ("Photo", "photo"),
    ("Specimen Signature/Thumb Impression", "signature"),
    ("Remarks", "remarks"),
)
LIN_LABEL = (
    "Registration Number of the establishment (Labour Identification Number (LIN) shall be the"
    " Registration Number of the Establishment)"
)


def _page(title: str, body: str, orientation: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{escape(title)}</title><style>{STYLE}@page{{size:A4 {orientation};margin:10mm}}</style></head>
<body>{body}</body></html>
"""


def _serial(firm: Establishment) -> str:
    return "Sr. No." if firm.state == MAHARASHTRA else "Sl. No."


def _head(form: str, title: str, firm: Establishment, pan: bool = True) -> str:
    rows = [
        ("Name of the Establishment", firm.name),
        ("Name of the Employer", firm.employer),
        ("Name of the Owner", firm.owner),
        *([("PAN/TAN of the Employer", firm.pan_tan)] if pan else []),
        (LIN_LABEL, firm.lin),
    ]
    cells = "".join(f'<tr><th scope="row">{k}</th><td>{escape(v)}</td></tr>' for k, v in rows)
    return (
        f'<h1>{form}</h1><p class="rule">{RULES[firm.state][form]}</p>'
        f'<h1>{title}</h1><table class="firm">{cells}</table>'
    )


def _number(value) -> str:
    return f"{int(value):,}" if value == int(value) else f"{value:,}"


def _show(value) -> str:
    return escape(f"{value:%d/%m/%Y}" if isinstance(value, date) else str(value or ""))


def employee_register_html(firm: Establishment, people: Sequence[Mapping]) -> str:
    """Form I, one page per person. Keys are those in EMPLOYEE_FIELDS."""
    pages = []
    for person in people:
        rows = "".join(
            f'<tr><td class="n">{i}.</td><td>{escape(label)}</td>'
            f"<td{' class=box' if key in ('photo', 'signature') else ''}>{_show(person.get(key))}</td></tr>"
            for i, (label, key) in enumerate(EMPLOYEE_FIELDS, 1)
        )
        pages.append(
            f"<section>{_head('FORM I', 'EMPLOYEE REGISTER', firm)}"
            f'<table><colgroup><col style="width:5%"><col style="width:40%"><col></colgroup>{rows}</table>'
            "<p>* (Highly Skilled/Skilled/Semi skilled/Unskilled)<br>"
            "** (Permanent/Temporary/Fixed Term/Trainee/Badli)</p></section>"
        )
    return _page("Form I, Employee Register", "".join(pages), "portrait")


def wage_row(slip: Payslip) -> dict:
    """Amounts for columns 10 to 28. Every earning and deduction is counted once, so the totals agree."""
    rate, earned = dict.fromkeys(Head, ZERO), dict.fromkeys(Head, ZERO)
    salary = [x for x in slip.earnings if x.code == "EARNING"]
    for item, line in zip(slip.employee.salary, salary, strict=True):
        rate[item.head] += item.amount
        earned[item.head] += line.amount
    extras = [x for x in slip.earnings if x.code in ("EXTRA", "LEAVE", "GRATUITY")]
    earned[Head.ALLOWANCE] += sum((x.amount for x in extras), ZERO)

    def deducted(code):
        return sum((x.amount for x in slip.deductions if x.code == code), ZERO)

    epf, esic, advance, tax = (deducted(code) for code in ("EPF_EE", "ESIC_EE", "ADVANCE", "TDS"))
    return {
        "rate": rate,
        "earned": earned,
        "overtime": sum((x.amount for x in slip.earnings if x.code == "OVERTIME"), ZERO),
        "epf": epf,
        "esic": esic,
        "advance": advance,
        "tax": tax if any(x.code == "TDS" for x in slip.deductions) else "",  # blank if not worked out
        "others": slip.total_deductions - epf - esic - advance - tax,
        "extras": extras,
        "other_lines": [x for x in slip.deductions if x.code not in ("EPF_EE", "ESIC_EE", "ADVANCE", "TDS")],
    }


def _table(groups: str, headings: Sequence[tuple[str, str]], rows: Sequence[Sequence]) -> str:
    """Cells given as numbers are right-aligned."""
    top = "".join(f"<th>{escape(label)}</th>" for label, _ in headings)
    numbers = "".join(f'<th class="c">({number})</th>' for _, number in headings)
    body = "".join(
        "<tr>"
        + "".join(
            f"<td>{escape(cell)}</td>" if isinstance(cell, str) else f'<td class="n">{_number(cell)}</td>'
            for cell in row
        )
        + "</tr>"
        for row in rows
    )
    return (
        f'<div class="scroll"><table class="wide"><thead>{groups}<tr>{top}</tr><tr>{numbers}</tr></thead>'
        f"<tbody>{body}</tbody></table></div>"
    )


def wage_register_html(
    run: PayrollRun,
    firm: Establishment,
    attendance: Mapping[str, Sequence[Day | None]],
    paid_on: date | None = None,
) -> str:
    """Form IV. Attendance is by employee ID; someone without it has days worked left blank."""
    first, second, third, notes = [], [], [], []
    # The national form numbers both Net Payment and Date of Payment as 28. Maharashtra corrected this.
    after = 29 if firm.state == MAHARASHTRA else 28
    period = run.period
    for number, slip in enumerate(run.payslips, 1):
        person, row = slip.employee, wage_row(slip)
        start = max(period.start, person.joined_on or period.start)
        end = min(period.end, person.left_on or period.end)
        days = attendance.get(person.id) or []
        worked = summarise(days, period, person.joined_on, person.left_on).worked if any(days) else ""
        who = [str(number), person.id, person.name]
        first.append(
            [*who, person.designation, person.department, "Monthly", f"{start:%d/%m/%Y} to {end:%d/%m/%Y}",
             worked, slip.month.overtime_hours, *row["rate"].values()]
        )  # fmt: skip
        second.append(
            [*who, *row["earned"].values(), row["overtime"], slip.gross, row["epf"], row["esic"], "", "", "",
             row["advance"], "", "", slip.total_deductions, row["others"], slip.net]
        )  # fmt: skip
        third.append([*who, f"{paid_on:%d/%m/%Y}" if paid_on else "", "", "", "", "", ""])
        if row["other_lines"]:
            listed = ", ".join(f"{x.label} {x.amount:,}" for x in row["other_lines"])
            notes.append(f"<li>{escape(person.name)}: others (27) are {escape(listed)}.</li>")
        if row["extras"]:
            listed = ", ".join(f"{x.label} {x.amount:,}" for x in row["extras"])
            notes.append(f"<li>{escape(person.name)}: allowances earned (15) include {escape(listed)}.</li>")
    who = [
        (_serial(firm), "1"),
        ("Sr. No. in Employee Register/ Employee Code", "2"),
        ("Name of the employee", "3"),
    ]
    parts = [
        _table(
            '<tr><th colspan="9"></th><th colspan="3" class="c">Rate of wages</th></tr>',
            [*who, ("Designation", "4"), ("Department", "5"),
             ("Duration of Payment of wages (Monthly/ Fortnightly/Weekly/ Daily/Piece rated)", "6"),
             ("Wage Period From-To", "7"), ("Total no. of days worked during the wage period", "8"),
             ("Total overtime hours worked or overtime production in case of piece workers", "9"),
             ("Basic", "10"), ("DA", "11"), ("Allowances", "12")],
            first,
        ),
        _table(
            '<tr><th colspan="3"></th><th colspan="5" class="c">Amount of wages earned</th>'
            '<th colspan="10" class="c">Deductions</th><th></th></tr>',
            [*who, ("Basic", "13"), ("DA", "14"), ("Allowances", "15"), ("Overtime", "16"),
             ("Total wages earned", "17"), ("EPF", "18"), ("ESIC", "19"), ("Society", "20"), ("Income Tax", "21"),
             ("Insurance", "22"), ("Advances", "23"), ("Recovery of Fine", "24"),
             ("Recovery on account of Damages/ Losses", "25"), ("Total Deductions", "26"), ("Others", "27"),
             ("Net Payment", "28")],
            second,
        ),
        _table(
            "",
            [*who, ("Date of Payment", str(after)), ("Receipt by employee/Bank transaction ID", str(after + 1)),
             ("Nature of acts and omissions for which fine imposed with date", str(after + 2)),
             ("Amount of fine imposed", str(after + 3)),
             ("Damage or loss caused to the employer by neglect or default of the employee", str(after + 4)),
             ("Signature of Employer/Employer Representative*", str(after + 5))],
            third,
        ),
    ]  # fmt: skip
    title = "REGISTER OF WAGES, OVERTIME, ADVANCES, FINES AND DEDUCTIONS FOR DAMAGE AND LOSS"
    body = (
        _head("FORM IV", title, firm)
        + "".join(parts)
        + "<p>*Note: Required in case register is maintained physically.</p>"
        + "<p>Blank columns are not recorded in SaralPay. Fill in any fines, damages, income tax, society or"
        " insurance deductions by hand.</p>" + (f"<p>Notes:</p><ul>{''.join(notes)}</ul>" if notes else "")
    )
    return _page(f"Form IV, Register of Wages, {period.start:%B %Y}", body, "landscape")


def _days_table(days: Sequence[Day | None], numbers: range) -> str:
    width = f' style="width:{100 * (1 + 2 * len(numbers)) / 23:.0f}%"'
    heads = "".join(f'<th colspan="2">{n}</th>' for n in numbers)
    in_out = "<th>In</th><th>Out</th>" * len(numbers)
    cells = ""
    for n in numbers:
        day = days[n - 1] if n <= len(days) else None
        if day and day.time_in:
            extra = "" if day.mark == "P" else f" {day.mark}"
            cells += f"<td>{day.time_in}{extra}</td><td>{day.time_out}</td>"
        else:
            cells += f'<td colspan="2">{day.mark if day else ""}</td>'
    signs = '<td colspan="2">&nbsp;</td>' * len(numbers)
    return (
        f'<table class="days"{width}><tr><th>Date</th>{heads}</tr><tr><th>Time</th>{in_out}</tr>'
        f"<tr><th></th>{cells}</tr><tr><th>Signature</th>{signs}</tr></table>"
    )


def attendance_register_html(
    run: PayrollRun, firm: Establishment, attendance: Mapping[str, Sequence[Day | None]], draft: bool = False
) -> str:
    """Form IX. Days with no mark are left blank."""
    period, blocks = run.period, []
    for number, slip in enumerate(run.payslips, 1):
        person = slip.employee
        days = attendance.get(person.id) or []
        worked = summarise(days, period, person.joined_on, person.left_on).worked if any(days) else ""
        identity = [str(number), person.id, person.name, person.designation, "", person.department]
        blocks.append(
            '<div class="person"><table><tr>'
            + "".join(
                f"<th>{h}<br>({i})</th>"
                for i, h in enumerate(
                    (_serial(firm), "Employee Code", "Name", "Designation", "Shift",
                     "Place of work/Section/Department"), 1)
            )
            + "</tr><tr>"
            + "".join(f"<td>{escape(v) or '&nbsp;'}</td>" for v in identity)
            + "</tr></table><p>Date and Time of attendance (7)</p>"
            + "".join(
                _days_table(days, span)
                for span in (range(1, 12), range(12, 22), range(22, period.days + 1))
            )
            + "<table><tr><th>Total number of days worked<br>(8)</th>"
            "<th>Total number of overtime hours worked<br>(9)</th>"
            "<th>Brief details of tour or assignment outside the work place, if any<br>(10)</th>"
            "<th>Signature of Register keeper*<br>(11)</th></tr>"
            f"<tr><td>{worked}</td><td>{slip.month.overtime_hours}</td><td>&nbsp;</td><td></td></tr></table></div>"
        )  # fmt: skip
    key = ", ".join(f"{mark} = {meaning}" for mark, (meaning, *_) in MARKS.items())
    body = (
        _head("FORM IX", "ATTENDANCE REGISTER CUM MUSTER ROLL", firm, pan=False)
        + f"<p><strong>For the Month of {period.start:%B %Y}</strong>"
        + (' <span class="draft">Draft: attendance can still change</span>' if draft else "")
        + f"</p><p>{key}.</p>"
        + "".join(blocks)
        + "<p>*Note: Required in case register is maintained physically.</p>"
    )
    return _page(f"Form IX, Attendance Register, {period.start:%B %Y}", body, "landscape")
