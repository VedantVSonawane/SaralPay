"""Run a payroll from a JSON file: python -m saralpay_engine sample/september-2026.json"""

import json
import sys
from datetime import date
from decimal import Decimal

from .models import Advance, Employee, Firm, MonthInput, PayItem, PayrollRun, Period
from .money import inr
from .payroll import calculate_run


def _items(rows) -> tuple[PayItem, ...]:
    return tuple(PayItem(**row) for row in rows)


def _employee(row: dict) -> Employee:
    dates = {k: date.fromisoformat(row[k]) for k in ("date_of_birth", "joined_on", "left_on") if row.get(k)}
    return Employee(**{**row, **dates, "salary": _items(row["salary"])})


def _month(row: dict) -> MonthInput:
    advances = tuple(Advance(**a) for a in row.get("advances", ()))
    return MonthInput(**{**row, "extras": _items(row.get("extras", ())), "advances": advances})


def load_run(text: str) -> PayrollRun:
    data = json.loads(text, parse_float=Decimal)
    return calculate_run(
        Firm(**data["firm"]),
        [_employee(row) for row in data["employees"]],
        {key: _month(row) for key, row in data.get("months", {}).items()},
        Period(**data["period"]),
    )


def render(run: PayrollRun) -> str:
    out = [f"{run.firm.name}: payroll for {run.period.start:%B %Y}"]

    def lines(title, rows):
        if rows:
            out.append(f"  {title}")
        for row in rows:
            out.append(f"    {row.label:<30}{inr(row.amount):>12}   {row.why}")

    def warnings(rows):
        for row in rows:
            out.append(f"  {'FIX BEFORE FILING' if row.blocking else 'CHECK'}: {row.message}")

    for slip in run.payslips:
        out.append(f"\n{slip.employee_name} ({slip.employee_id}), {slip.paid_days} paid days")
        lines("Earnings", slip.earnings)
        lines("Basis", (slip.statutory_wages,))
        lines("Deductions", slip.deductions)
        lines("Paid by employer", slip.employer)
        out.append(
            f"  Gross {inr(slip.gross)} - deductions {inr(slip.total_deductions)} = net {inr(slip.net)}"
        )
        warnings(slip.warnings)
    out.append("\nFirm totals")
    lines("Charges on firm totals", run.firm_charges)
    out.append(f"  Net pay for everyone: {inr(sum(s.net for s in run.payslips))}")
    warnings(run.warnings)
    out.append("\nNot included yet: Professional Tax, LWF and income tax (TDS).")
    return "\n".join(out)


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    sys.stdout.reconfigure(encoding="utf-8")
    with open(sys.argv[1], encoding="utf-8") as file:
        print(render(load_run(file.read())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
