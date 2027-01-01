"""Run a payroll from a JSON file, and optionally write payslips and filing files."""

import argparse
import sys
from datetime import date
from pathlib import Path

from .models import PayrollRun
from .money import inr
from .output import build_files, write_files
from .payload import load_run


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
        out.append(f"\n{slip.employee.name} ({slip.employee.id}), {slip.paid_days} paid days")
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
    parser = argparse.ArgumentParser(prog="python -m saralpay_engine", description=__doc__)
    parser.add_argument("payroll", type=Path, help="JSON file, such as sample/october-2026.json")
    parser.add_argument("--out", type=Path, help="new or empty folder for payslips and filing files")
    parser.add_argument(
        "--issued", type=date.fromisoformat, default=date.today(), help="payslip date, YYYY-MM-DD"
    )
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    run = load_run(args.payroll.read_text(encoding="utf-8"))
    print(render(run))
    if not args.out:
        return 0
    files, blocked = build_files(run, args.issued)
    write_files(args.out, files)
    print(f"\nWrote {len(files)} files to {args.out}")
    for message in blocked:
        print(f"NOT WRITTEN: {message}")
    return 1 if blocked else 0


if __name__ == "__main__":
    raise SystemExit(main())
