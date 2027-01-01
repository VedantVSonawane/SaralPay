# Legal rules

Checked on 1 January 2027 by reading the sources below. **No accountant or lawyer has checked them**, so ask one
before paying real people. Rules marked `checked` in `saralpay_engine/rules/` were compared with official text.
Those marked `unverified` still rest partly on secondary sources or on our assumptions. Everything still open is listed as
a question in the [accountant's checklist](accountant-checklist.md).

## What the check changed

| Point | Before | Now |
| --- | --- | --- |
| 50% wage test | Left out the employer's PF share | Counts the employer's PF and pension share, so statutory wages are slightly higher when basic and DA are under half |
| ESIC low-wage exemption | Divided the month's wages by paid days | Divides the full month's wages by 26 |
| 50% deduction limit | Measured against statutory wages | Also counts HRA, conveyance and overtime, as the Code's second proviso to s.2(y) says; bonus does not count |
| September 2026 EPF split | Our reading | Confirmed: EPFO's own FAQ gives the same method and amounts |

## National rules

| Point | What SaralPay does | Basis |
| --- | --- | --- |
| EPF ceiling | ₹15,000 to 16 Sep 2026, ₹25,000 from 17 Sep 2026, each applied to its days in September | [EPFO FAQ][epfo], [PIB][pib] |
| EPF rates | Employee 12%, EPS 8.33%, EDLI 0.5%, admin 0.5% with a ₹500 minimum | [EPFO FAQ][epfo] |
| EPF or EPS membership that begins on 17 Sep 2026 | **Not handled.** Work out that person's September by hand | [EPFO FAQ][epfo], Q7 |
| 10% EPF rate | For firms allowed to use it | Not checked |
| 50% wage test | From 21 Nov 2025, excluded pay above half of the total counts as wages. Overtime, statutory bonus and the employer's PF share are in the total | Code on Wages, s.2(y); [Ministry FAQ, March][faqmar]; [October][faqoct] |
| ESIC rates | Employee 0.75%, employer 3.25%, rounded up to the next rupee | Social Security (Central) Rules, 2026, rule 19 |
| ESIC employer rounding | Once, on the firm's total | **Unclear.** The rule can be read as rounding for each person. Compare with the portal's challan |
| ESIC ceiling | ₹21,000, or ₹25,000 with a disability | S.O. 6339(E), 20 Nov 2026, from secondary sources |
| ESIC low-wage exemption | No employee share at ₹176 a day or less | S.O. 6338(E), from secondary sources |
| ESIC contribution periods | April to September, October to March | ESI (General) Regulations, 2026, from secondary sources |
| Overtime | Twice statutory wages ÷ 26 ÷ 8 | Rate read in the rules. Using statutory wages as the base is an **assumption** |
| Deduction limit | Advance recovery stops when deductions reach 50% | Code on Wages, s.18 |
| Bonus and arrears | Statutory bonus is excluded pay; arrears count as wages in the month paid | **Assumption** for arrears |

## Maharashtra

| Point | What SaralPay does | Basis |
| --- | --- | --- |
| Profession Tax, men | Nil to ₹7,500; ₹175 to ₹10,000; then ₹200, and ₹300 in February | [Official schedule][pt] |
| Profession Tax, women | Nil to ₹25,000; then ₹200, and ₹300 in February | [Official schedule][pt] |
| Gender missing | Approval waits if it would change the tax. For a transgender employee the men's rate is used with a warning, because the law names only men and women | **Assumption** |
| Pay for Profession Tax | Pay actually earned, with overtime and arrears, without bonus or reimbursements | Bonus is excluded by s.2(h). Including overtime is an **assumption** |
| Exempt people | Age 65 by month end is automatic. A tick in Set up covers the rest, such as a person with a benchmark disability, or a parent of a child with one, who has a certificate | s.27A, from a secondary source |
| Profession Tax due date | 15th of the next month | Rule 11, as amended on 28 Feb 2026, from a secondary source |
| Firms allowed to file once a year | Reminder only. **Sources disagree** on the tax limit for this | Check on mahagst.gov.in |
| The employer's own Profession Tax (PTEC) | **Not included** | |
| Labour Welfare Fund | ₹25 from each employee and ₹75 from the firm, in June and December, for everyone on the register on the last day | [Maharashtra Act 25 of 2024][lwf] |
| Who is left out | A tick in Set up, for managers, supervisors paid above ₹3,500 and apprentices | s.2(2), from a secondary source |
| Which firms | A warning from 5 people | Secondary source; depends on the kind of firm |
| Labour Welfare Fund due date | 14 July and 14 January ("before the 15th") | s.6BB, from a secondary source |
| Registers | Forms I, IV and IX, kept for five years | [Maharashtra Wage Rules, 2026][mh], rule 40 |
| Wage slip | Form V | [Maharashtra Wage Rules, 2026][mh], rule 41 |

Profession Tax and the Labour Welfare Fund start in April 2023 and March 2024 in our data. Earlier months are refused.
Minimum wages and bonus eligibility are not calculated or checked.

## Income tax (TDS)

From the [Income-tax Act, 2025][ita], [Finance Act, 2026][fa] and [Income-tax Rules, 2026][itr], for tax year 2026-27.

| Point | What SaralPay does | Basis |
| --- | --- | --- |
| Monthly deduction | Estimates the year's tax each month, takes off what is already deducted, and spreads the rest over the months left | s.392(1) and (5) |
| Default regime | 5% above ₹4 lakh, rising by 5% every ₹4 lakh to 30% above ₹24 lakh; ₹75,000 standard deduction; no tax up to ₹12 lakh, with marginal relief just above | s.19, s.156, s.202 |
| Old regime, if the employee opts out | 5%, 20% and 30%, with higher free limits from age 60 and 80; ₹50,000 standard deduction; Profession Tax; no tax up to ₹5 lakh | s.19, s.156; Finance Act, First Schedule, Part III |
| Surcharge and cess | Surcharge from ₹50 lakh, with marginal relief; 4% cess | Finance Act, s.2 |
| No PAN | At least 20% of the month's pay, if any tax is due | s.397(2) |
| Due date | 7th of the next month; 30 April for March | Rule 218. Counted from the wage month, so pay made later is due later |
| Quarterly statement | An Excel worksheet with the columns of Form 138, Annexure I | Rule 219. SaralPay does not make the file to upload |
| Which months count | Wage months April to March, even if March is paid in April | **Assumption** |
| Future months | Full current salary until March or the last working day, without overtime or bonus | **Assumption** |
| Old-regime claims | One yearly total, entered after the firm checks Form 124. SaralPay does not check limits such as HRA | Rule 205 |
| Income tax and the 50% deduction limit | Income tax is taken in full, and advance recovery gives way | **Unclear** in the Ministry's FAQ |
| Earlier months not approved | Approval waits if any tax is due. With earlier pay entered in Set up, only last month's draft is noticed | Enter all pay that is not in SaralPay |
| Residence | Everyone is taken to be resident in India | **Assumption** |
| Later tax years | Rates of 2026-27, with a warning | |

**Not included:** the value of perquisites, employer PF above ₹7.5 lakh a year, employer NPS, house-property loss, relief for
arrears, the year-end Annexure II, and Form 130 (the yearly certificate, which must come from the tax portal).

## Final settlement

For anyone whose last working day is in the month. It is part of that month's pay run.

| Point | What SaralPay does | Basis |
| --- | --- | --- |
| Gratuity, who gets it | Five completed years. One year on a fixed-term contract. No minimum after death or disablement. Firms with 10 or more people | [Code on Social Security][ss], s.53 and First Schedule; [Ministry FAQ][faqoct], Q71 to 76 |
| Gratuity, how much | Last monthly statutory wages × 15/26 for each year, up to ₹20 lakh. More than six months counts as a year. To the day for a fixed-term contract or after death | s.53(2) and (3); FAQ Q102, Q106, Q129. Counting to the day is our reading of "pro rata" |
| Unbroken service | Assumed from joining to the last working day | s.54 has exceptions |
| 4 years and 240 days | Left out, with a warning | **Unclear**; courts have differed |
| Unused leave | Days entered by the firm × monthly statutory wages ÷ 26 | [OSH Code][osh], s.32(1)(vi); [Maharashtra Shops Act][shops], s.18. The rate is an **assumption** |
| EPF, ESIC and the 50% test | Leave and gratuity are left out | FAQ Q7, Q8 and Q23 |
| Profession Tax | Leave and gratuity are left out | **Assumption** |
| Income tax | Gratuity is free of tax up to ₹20 lakh. Leave is free up to the least of four limits | [Income-tax Act][ita], s.19(1), serial numbers 5 and 14. The ₹25 lakh limit is from the old Act and is an **assumption** |
| Advances | All that is left is recovered, but only up to half of the last month's wages | Code on Wages, s.18 |
| When to pay | Wages and leave within two working days; gratuity within 30 days. After retirement or death, wages by the 7th and leave within two months | Code on Wages, s.17; OSH Code, s.32; Code on Social Security, s.56 |

**Not included:** notice pay, retrenchment compensation, the year's statutory bonus, interest on late gratuity, and the notice of
gratuity the employer must send.

## Files and registers

| Point | What SaralPay does | Confidence |
| --- | --- | --- |
| Form IV allowances earned | Include bonus, arrears and reimbursements, listed in a note, so that the totals agree with net pay | **Assumption** |
| Form IV "Others" | Profession Tax and the Labour Welfare Fund, listed in a note | **Assumption** |
| Form IV date of payment | The day the pay run was marked paid | **Assumption** |
| Form IV and IX days worked | Present 1, half day 0.5; paid leave, weekly offs and holidays 0 | **Assumption** |
| Half day | The other half is unpaid | **Assumption** |
| Wage slip bank account | Only the last 4 digits | Our choice, for privacy |
| ECR columns | UAN, name, gross, EPF, EPS and EDLI wages, EPF share, EPS share, difference, NCP days, refund of advances, separated by `#~#` | Two secondary sources agree |
| ECR gross wages | All pay except reimbursements | **Assumption** |
| ECR NCP days | Unpaid days while in service; a half day is rounded down; days before joining are left out | **Assumption** |
| ESIC columns | Six text columns in an .xls file, days rounded up | One secondary source. **Compare with the portal's own template** |
| ESIC wages | Whole rupees | **Assumption** |
| ESIC leavers | Reported the month after leaving, with 0 days, a reason code and the last working day | One secondary source |
| ESIC leaver covered or not | From last month's approved pay run; if there is none, anyone with an ESIC number | **Assumption** |
| Bank details | IFSC must look like `ABCD0123456`; account numbers 6 to 20 letters and digits. Neither is checked with the bank | The length is an **assumption** |

No file has been tried on a real portal. Compare each challan with `contributions-*.txt` before relying on it.

[ss]: https://egazette.gov.in/WriteReadData/2020/222111.pdf
[osh]: https://egazette.gov.in/WriteReadData/2020/222112.pdf
[shops]: https://cdnbbsr.s3waas.gov.in/s36a4cbdaedcbda0fa8ddc7ea32073c475/uploads/2025/02/202502111130271647.pdf
[ita]: https://egazette.gov.in/WriteReadData/2025/265620.pdf
[fa]: https://egazette.gov.in/WriteReadData/2026/271439.pdf
[itr]: https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-03/En-Notified-IT-Rules-2026-20-03-2026.pdf
[epfo]: https://pmvbry-cdn.epfindia.gov.in/wp-content/uploads/2026/09/EPFO_Wage_Ceiling_FAQs.pdf
[pib]: https://www.pib.gov.in/PressReleasePage.aspx?PRID=2314111
[faqmar]: https://labour.maharashtra.gov.in/sites/default/files/2026-04/faqs-on-labour-codes-dated-16-03-2026.pdf
[faqoct]: https://www.labour.gov.in/static/uploads/2026/11/da640b1558a315e81e22ce5ac12f463f.pdf
[mh]: https://labour.maharashtra.gov.in/sites/default/files/2026-11/maharashtra-wage-rules-2026-final.pdf
[pt]: https://www.mahagst.gov.in/public/uploads/menufiles/PT%20Rate%20Schedule%20updated%20upto%2031.03.2025%20%281%29%20%281%29.pdf
[lwf]: https://www.ramco.com/hubfs/Maharashtra-labour-welfare-fund-amendment-act-2024.pdf
