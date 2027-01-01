"""Turn JSON into a payroll run, and a payroll run into JSON for the screens."""

import json
from datetime import date
from decimal import Decimal

from .filing import ESIC_LEAVING_REASONS, check_leaver, due_date, dues, filing_problems
from .models import (
    Advance,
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
    Settlement,
    TaxInput,
)
from .money import ZERO
from .payroll import calculate_run
from .rules import load_rules
from .settlement import deadlines


def _items(rows) -> tuple[PayItem, ...]:
    return tuple(PayItem(**row) for row in rows)


def _employee(row: dict) -> Employee:
    dates = {k: date.fromisoformat(row[k]) for k in ("date_of_birth", "joined_on", "left_on") if row.get(k)}
    return Employee(**{**row, **dates, "salary": _items(row["salary"])})


def _month(row: dict) -> MonthInput:
    advances = tuple(Advance(**a) for a in row.get("advances", ()))
    tax = TaxInput(**row.get("tax", {}))
    if settled := row.get("settlement"):
        paid_on = date.fromisoformat(settled["paid_on"]) if settled.get("paid_on") else None
        settled = Settlement(**{**settled, "paid_on": paid_on})
    return MonthInput(
        **{
            **row,
            "extras": _items(row.get("extras", ())),
            "advances": advances,
            "tax": tax,
            "settlement": settled or None,
        }
    )


def parse_json(text: str | bytes):
    return json.loads(text, parse_float=Decimal)


def run_from_dict(data: dict) -> PayrollRun:
    return calculate_run(
        Firm(**data["firm"]),
        [_employee(row) for row in data["employees"]],
        {key: _month(row) for key, row in data.get("months", {}).items()},
        Period(**data["period"]),
        [
            EsicLeaver(**{**row, "last_day": date.fromisoformat(row["last_day"])})
            for row in data.get("esic_leavers", ())
        ],
    )


def load_run(text: str) -> PayrollRun:
    return run_from_dict(parse_json(text))


def _line(line: Line) -> dict:
    return {
        "code": line.code,
        "label": line.label,
        "amount": str(line.amount),
        "why": line.why,
        "base": None if line.base is None else str(line.base),
        "rate": None if line.rate is None else str(line.rate),
        "rules": list(line.rule_ids),
    }


def _warning(warning: PayWarning) -> dict:
    return {"code": warning.code, "message": warning.message, "blocking": warning.blocking}


def _settlement(slip: Payslip) -> dict:
    settled = slip.month.settlement
    return {
        "tax_free": str(slip.tax_free),
        "paid_amount": str(settled.paid_amount),
        "paid_on": settled.paid_on.isoformat() if settled.paid_on else None,
        "to_pay": str(slip.net - settled.paid_amount),
        "due": {k: v.isoformat() for k, v in deadlines(slip.employee.left_on, settled.reason).items()},
    }


def run_to_dict(run: PayrollRun) -> dict:
    """Amounts are strings, so no precision is lost on the way to the browser."""
    employer = sum((x.amount for s in run.payslips for x in s.employer), ZERO)
    employer += sum((x.amount for x in run.firm_charges), ZERO)
    return {
        "payslips": [
            {
                "id": s.employee.id,
                "name": s.employee.name,
                "paid_days": str(s.paid_days),
                "gross": str(s.gross),
                "deducted": str(s.total_deductions),
                "net": str(s.net),
                "wages": _line(s.statutory_wages),
                "earnings": [_line(x) for x in s.earnings],
                "deductions": [_line(x) for x in s.deductions],
                "employer": [_line(x) for x in s.employer],
                "warnings": [_warning(w) for w in s.warnings],
                # Left out for everyone else, so that pay runs approved before settlements existed still match
                **({"settlement": _settlement(s)} if s.settled else {}),
            }
            for s in run.payslips
        ],
        "esic_covered": [s.employee.id for s in run.payslips if s.esic_covered],
        "esic_leavers": [
            {
                "name": x.name,
                "last_day": x.last_day.isoformat(),
                "reason": ESIC_LEAVING_REASONS.get(x.reason, ""),
                "problems": check_leaver(x, run),
            }
            for x in run.esic_leavers
        ],
        "firm_charges": [_line(x) for x in run.firm_charges],
        "warnings": [_warning(w) for w in run.warnings],
        "totals": {
            "gross": str(sum((s.gross for s in run.payslips), ZERO)),
            "deducted": str(sum((s.total_deductions for s in run.payslips), ZERO)),
            "net": str(sum((s.net for s in run.payslips), ZERO)),
            "employer": str(employer),
        },
        "filing_problems": filing_problems(run),
        "due_date": due_date(run).isoformat(),
        "dues": [
            {"name": d["name"], "due": d["due"].isoformat(), "note": d["note"], "total": str(d["total"])}
            for d in dues(run)
        ],
        "rules": {
            rule.id: {"source": rule.source, "status": rule.status, "from": rule.effective_from.isoformat()}
            for family in load_rules().values()
            for rule in family
        },
    }
