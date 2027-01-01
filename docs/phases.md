# Phases

From the SRS week plan and the pitch deck roadmap.

| Phase | Scope | Status |
| --- | --- | --- |
| 1a | Dated rules, payroll engine, explanations, warnings, tests (FR4, FR5, FR6; the calculations in FR3 and FR13) | Built; rules need verification |
| 1b | Frappe, MariaDB and HRMS in Docker; employee, attendance and payroll records; sign-in and roles (FR1, FR2, FR3) | Not started |
| 2 | Draft to approved to paid, locking, audit log (FR9, FR14); screens from the prototype | Not started |
| 3 | Payslip PDF, EPF ECR and ESIC files, due dates and challans (FR7, FR15) | Not started |
| 4 | One State's registers (FR8), security checks, demo | Needs a State chosen |
| Later | PT, LWF, TDS, final settlement (FR17); more States; languages; employee self-service | Not started |

## Decisions

- The engine is separate from Frappe, so it can be tested quickly and a failed run saves nothing.
- Money is `Decimal`. Floats are refused.
- Rates and ceilings are dated data. A month before the first recorded rule is refused, not guessed.
- Frappe's India Payroll app was read as a reference for the September 2026 day-by-day method. No code was copied.
