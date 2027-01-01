# Phases

From the SRS week plan and the pitch deck roadmap.

| Phase | Scope | Status |
| --- | --- | --- |
| 1a | Dated rules, payroll engine, explanations, warnings, tests (FR4, FR5, FR6; the calculations in FR3 and FR13) | Built; rules checked by us against official sources, not by an accountant |
| 1b | Frappe and MariaDB in Docker; employee, attendance and payroll records; sign-in and roles (FR1, FR2, FR3) | Built, on Frappe only. See the first decision below |
| 2 | Screens from the prototype; draft to approved to paid, locking and audit log (FR9, FR14) | Built |
| 3 | Payslips, EPF ECR and ESIC files, due dates and challan numbers (FR7, FR15); bank payment list | Built; files not yet tried on the portals |
| 4a | Daily attendance; employee, wage and attendance registers (FR2, FR8) | Built |
| 4b | Maharashtra: Profession Tax, Labour Welfare Fund, registers and wage slip; [rule check](rules.md); [security check](security.md); [tour](walkthrough.md) | Built |
| 5 | Income tax on salary: monthly TDS, both regimes, due dates, Form 138 worksheet (part of FR17) | Built; the statement and Form 130 are made on the tax portal |
| 6 | Final settlement: unused leave, gratuity, due dates, early payment and a printable statement (rest of FR17) | Built; no notice pay or retrenchment compensation |
| 7 | Accounts: sign-up, approval, invitations, profiles, codes by email. Daily backups, health check, error log, GitHub checks, [runbook](runbook.md), [hosting plan](hosting.md) | Built; real email and hosting need your team |
| 8 | Employee import from Excel or CSV, with a template (FR11) | Built |
| 9 | New firms start empty; real mailbox through `deploy/mail.ps1`; invitations can be sent again; dark mode, one set of colours, and motion that turns off for people who ask their device for less | Built |
| Next | [What is left before real use](production.md) | Needs your team |
| Later | Annual returns; more States; languages; employee self-service | Not started |

## Left out of the connected screens

The prototype had these with made-up calculations. They return when the engine supports them:
contractors, CTC split and claiming a reimbursement with a receipt.

## Decisions

- **Changed from the SRS:** SaralPay runs on the Frappe framework alone, without Frappe HR and India Payroll.
  Our engine already does the calculations those would provide, and India Payroll needs an unreleased Frappe
  version (17). Update section 12 of the SRS, or add them later if the team wants their HR features.
- Accountants prepare pay runs; only an admin approves, reopens or marks them paid.
- An approved pay run keeps its own copy of the inputs and amounts, so later changes to an employee or a rule
  do not alter it. Paid is final.
- Advance balances go down when a pay run is marked paid. Only one month can be approved and unpaid at a time.
- The bank account number is encrypted, and only its last four digits are shown.
- The bank payment list is a plain Excel file, not a particular bank's upload format. Only an admin can download
  it, because it has full account numbers. It uses the bank details locked at approval.
- ESIC leavers are found from each employee's last working day. A month cannot be approved until each has a
  reason, because paid is final and the ESIC file could not be corrected afterwards.
- Attendance is one short mark a day, typed or pasted from Excel. Unpaid days come from it for anyone with marks;
  days not marked count as paid, and the Pay run page says how many there are.
- Maharashtra is the first State. Without a State, SaralPay uses only the national rules and forms.
- Income tax details (regime, claims, earlier pay) belong to one tax year and are ignored in the next.
- A month with income tax due cannot be approved while earlier months of the tax year are missing, because the tax would
  be wrong.
- A final settlement is part of the last month's pay run, so it is taxed, locked and filed once. What was already paid is
  entered, and the bank list has only the rest.
- Registers never show invented data. What SaralPay does not record is left blank to fill in by hand.
- Aadhaar and PAN are optional and encrypted. Only an admin can open the employee register, which shows them in full.
- Anyone can ask for an account, but only an admin gives access. One SaralPay holds one firm.
- An import adds everyone in the file or nobody, and never changes people already saved. Dates are read day first.
- The engine is separate from Frappe, so it can be tested quickly and a failed run saves nothing.
- Money is `Decimal`. Floats are refused.
- Rates and ceilings are dated data. A month before the first recorded rule is refused, not guessed.
- Payslips are printable web pages, one file per employee, so each can be shared privately.
- A filing file is refused, with every problem listed, when a number is missing, invalid or repeated.
- Frappe's India Payroll app was read as a reference for the September 2026 day-by-day method. No code was copied.
