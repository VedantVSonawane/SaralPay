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
| ESIC rounding | Each employee's share, and the employer's share on the firm total, round up | **Check on the ESIC portal** |
| ESIC low-wage exemption | No employee share at ₹176 a day or less | One secondary source |
| ESIC contribution period | Coverage continues until 30 Sep or 31 Mar after a raise | **Check it still applies under the Code** |
| 50% wage rule | Excess excluded pay counts for both EPF and ESIC, from 21 Nov 2025 | Check how the employer's PF share should count; it is left out of the total |
| Deduction limit | Advance recovery stops when deductions reach 50% of wages | Check the Code on Wages, s.18 |
| Overtime | 2 × wages ÷ 26 days ÷ 8 hours; treated as excluded pay | Firm setting; depends on the State |
