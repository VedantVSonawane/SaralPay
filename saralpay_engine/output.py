"""Build every output file in memory first, so a failure never leaves half a set on disk."""

import re
from datetime import date
from pathlib import Path

from .filing import FilingError, ecr_text, esic_xls, summary_text
from .models import PayrollRun
from .payslip import payslip_html
from .settlement import settlement_html


def build_files(run: PayrollRun, issued_on: date) -> tuple[dict[str, bytes], list[str]]:
    """Returns files by relative path, and the reason for any filing file left out."""
    month = f"{run.period.year}-{run.period.month:02}"
    files: dict[str, bytes] = {}
    for slip in run.payslips:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", slip.employee.id):
            raise ValueError(f"Employee ID {slip.employee.id!r} can use only letters, numbers, - and _")
        path = f"payslips/{month}-{slip.employee.id.upper()}.html"
        if path in files:
            raise ValueError(f"Employee IDs differ only by capital letters: {slip.employee.id}")
        files[path] = payslip_html(run, slip, issued_on).encode()
        if slip.settled:
            files[path.replace("payslips/", "settlements/")] = settlement_html(
                run, slip, issued_on, False
            ).encode()

    blocked = []
    for registered, path, build in (
        (run.firm.epf_registered, f"epf-ecr-{month}.txt", lambda: ecr_text(run).encode("ascii")),
        (run.firm.esic_registered, f"esic-{month}.xls", lambda: esic_xls(run)),
    ):
        if registered:
            try:
                files[path] = build()
            except FilingError as error:
                blocked.append(str(error))
    files[f"contributions-{month}.txt"] = summary_text(run).encode()
    return files, blocked


def write_files(folder: Path, files: dict[str, bytes]) -> None:
    """Refuses a folder with anything in it, so an old file is never uploaded by mistake."""
    if folder.exists() and any(folder.iterdir()):
        raise FileExistsError(f"{folder} is not empty. Choose a new folder.")
    for path, content in files.items():
        target = folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
