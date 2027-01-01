"""Wage slip in the order of Form V, with each amount explained.

The national and Maharashtra forms have the same fields and differ only in the rule cited.
"""

from datetime import date
from html import escape

from .models import MAHARASHTRA, Head, Line, PayrollRun, Payslip
from .money import ZERO, inr

STYLE = """
body{font:15px/1.5 system-ui,"Segoe UI",sans-serif;color:#1e293b;background:#f1f5f9;margin:0}
main{max-width:760px;margin:24px auto;background:#fff;padding:32px;box-sizing:border-box}
header{display:flex;justify-content:space-between;gap:24px;border-bottom:2px solid #1e293b;padding-bottom:12px}
h1{font-size:20px;margin:0}h2{font-size:16px;margin:28px 0 8px}p{margin:0}
table{width:100%;border-collapse:collapse}th,td{padding:6px 0;text-align:left;vertical-align:top;
border-bottom:1px solid #e2e8f0}th{font-weight:400;color:#475569}
.n{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;padding-left:16px}
.sub th{padding-left:20px}.net th,.net td{font-weight:700;font-size:17px;color:#1e293b}
.why{color:#475569;font-size:13px}.right{text-align:right}
@media(max-width:600px){main{margin:0;padding:16px}header{flex-direction:column;gap:8px}.right{text-align:left}}
@media print{body{background:#fff;font-size:11px;line-height:1.35}main{margin:0;padding:0;max-width:none}
h1{font-size:15px}h2{font-size:12px;margin:12px 0 3px}.net th,.net td{font-size:13px}
th,td{padding-top:2.5px;padding-bottom:2.5px}.why{font-size:9.5px}tr{break-inside:avoid}@page{size:A4;margin:12mm}}
"""


def _mask(account: str) -> str:
    return f"ending {account[-4:]}" if len(account) > 4 else ""


def _row(label: str, value: str, css: str = "") -> str:
    shown = escape(value) if value else "Not recorded"
    return f'<tr class="{css}"><th scope="row">{escape(label)}</th><td class="n">{shown}</td></tr>'


def _why(line: Line) -> str:
    return (
        f'<tr><td>{escape(line.label)}<div class="why">{escape(line.why)}</div></td>'
        f'<td class="n">{inr(line.amount)}</td></tr>'
    )


def payslip_html(run: PayrollRun, slip: Payslip, issued_on: date) -> str:
    person, period = slip.employee, run.period
    wage_period = f"{period.start:%d %b %Y} to {period.end:%d %b %Y}"

    def rate(head):
        return inr(sum((i.amount for i in person.salary if i.head is head), ZERO))

    def paid(code):
        return sum((x.amount for x in (*slip.earnings, *slip.deductions) if x.code == code), ZERO)

    pf, esi = paid("EPF_EE"), paid("ESIC_EE")
    rule = (
        "Form V, rule 41, Maharashtra Wage Rules, 2026"
        if run.firm.state == MAHARASHTRA
        else "Form V, rule 52, Wages (Central) Rules, 2026"
    )
    form = "".join(
        (
            _row("1. Name of employee", person.name),
            _row("2. Father's, mother's or spouse's name", person.father_or_spouse_name),
            _row("3. Designation", person.designation),
            _row("4. UAN", person.uan),
            _row("5. Bank account number", _mask(person.bank_account)),
            _row("6. Wage period", wage_period),
            '<tr><th scope="row" colspan="2">7. Rate of wages payable (monthly)</th></tr>',
            _row("a. Basic", rate(Head.BASIC), "sub"),
            _row("b. DA", rate(Head.DA), "sub"),
            _row("c. Allowances", rate(Head.ALLOWANCE), "sub"),
            _row("8. Total attendance", f"{slip.paid_days} paid days of {period.days}"),
            _row("9. Overtime wages", inr(paid("OVERTIME"))),
            _row("10. Gross wages payable", inr(slip.gross)),
            _row("11. Total deductions", inr(slip.total_deductions)),
            _row("a. PF", inr(pf), "sub"),
            _row("b. ESI", inr(esi), "sub"),
            _row("c. Others", inr(slip.total_deductions - pf - esi), "sub"),
            _row("12. Net wages paid", inr(slip.net), "net"),
        )
    )
    sections = "".join(
        f"<h2>{title}</h2><table>{''.join(_why(x) for x in lines)}</table>"
        for title, lines in (
            ("How your pay was worked out", slip.earnings),
            ("Why each amount was deducted", slip.deductions),
            ("Wages used for EPF and ESIC", (slip.statutory_wages,)),
            ("Paid by your employer, not deducted from you", slip.employer),
        )
        if lines
    )
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Wage slip, {escape(person.name)}, {period.start:%B %Y}</title><style>{STYLE}</style></head>
<body><main><header><div><h1>{escape(run.firm.name)}</h1><p>{escape(run.firm.address)}</p></div>
<div class="right"><h1>Wage slip</h1><p>{period.start:%B %Y}</p><p>Issued {issued_on:%d %b %Y}</p></div></header>
<table>{form}</table>{sections}<p class="why">{rule}</p></main></body></html>
"""
