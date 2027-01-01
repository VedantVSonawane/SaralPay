# Rules to verify

Every rule in `saralpay_engine/rules/india.json` is marked `unverified`. They came from the SRS, secondary
articles and general knowledge, not from reading the gazette. Ask an accountant or check the official
text, then change `status` to `verified` and record the document in `source`.

| Point | What the engine does | Confidence |
| --- | --- | --- |
| EPF ceiling | ₹15,000 to 16 Sep 2026, ₹25,000 from 17 Sep 2026 | Several secondary sources agree |
| September 2026 | Applies each ceiling to the days it was in force | **Sources disagree.** Check EPFO's FAQ |
| Joining or leaving in September 2026 | Weights the ceilings by days in service | **Assumption.** India Payroll treats some joiners differently |
| EPS | 8.33% of capped wages; stops at 58 | Rate well supported |
| EDLI, admin | 0.5% each on firm totals; admin minimum ₹500 | Secondary sources |
| ESIC ceiling | ₹21,000, or ₹25,000 with a disability; coverage ignores overtime and unpaid leave | Ceiling well supported |
| ESIC rounding | Each employee's share, and the employer's share on the firm total, round up | Matches one payroll vendor's guide; check on the portal |
| ESIC low-wage exemption | No employee share at ₹176 a day or less | One secondary source |
| ESIC contribution period | Coverage continues until 30 Sep or 31 Mar after a raise | **Check it still applies under the Code** |
| 50% wage rule | Excess excluded pay counts for both EPF and ESIC, from 21 Nov 2025 | Check how the employer's PF share should count; it is left out of the total |
| Deduction limit | Advance recovery stops when deductions reach 50% of wages | Check the Code on Wages, s.18 |
| Bonus and arrears | On screen, statutory bonus is excluded pay and arrears count as wages | **Assumption** |
| Overtime | 2 × wages ÷ 26 days ÷ 8 hours; treated as excluded pay | Firm setting; depends on the State |

## File formats

| Point | What the files do | Confidence |
| --- | --- | --- |
| Wage slip | Follows Form V, rule 52, Wages (Central) Rules, 2026 (G.S.R. 343(E), 8 May 2026); bank account shows only the last 4 digits | Read from the gazette. **State rules may need a different form** |
| Registers | Forms I, IV and IX, rule 51, Wages (Central) Rules, 2026 (G.S.R. 343(E), 8 May 2026), kept for five years after the last entry. In Form IV the gazette numbers both Net Payment and Date of Payment as (28), and so do we | Read from the gazette. **Most small firms need their State's forms** |
| Form IV allowances earned | Include bonus, arrears and reimbursements, listed in a note, so that the totals agree with net pay | **Assumption** |
| Form IV date of payment | The day the pay run was marked paid | **Assumption** |
| Form IV and IX days worked | Present 1, half day 0.5; paid leave, weekly offs and holidays 0 | **Assumption** |
| Half day | The other half is unpaid | **Assumption** |
| ECR columns | UAN, name, gross, EPF, EPS and EDLI wages, EPF share, EPS share, difference, NCP days, refund of advances, separated by `#~#` | Two secondary sources agree; EPFO's own file was not available |
| ECR gross wages | All pay except reimbursements | **Assumption** |
| ECR NCP days | Unpaid days while in service; a half day is rounded down; days before joining are left out | **Assumption.** India Payroll counts days before joining |
| ESIC columns | Six text columns in an .xls file, days rounded up | One detailed source. **Compare the headings with the portal's own template** |
| ESIC wages | Whole rupees, so our totals match what the portal calculates | **Assumption** |
| ESIC leavers | Reported the month after leaving, with 0 days, a reason code and the last working day | One detailed source |
| ESIC leaver covered or not | From last month's approved pay run; if there is none, anyone with an ESIC number | **Assumption** |
| Bank details | IFSC must look like `ABCD0123456`; account numbers 6 to 20 letters and digits. Neither is checked with the bank | IFSC pattern is standard; the length is an **assumption** |
| Due date | 15th of the next month for both | Secondary sources |

Try each file on the real portal, and compare the challan with `contributions-*.txt`, before relying on it.
