# Guided tour

About 7 minutes, with made-up people. The amounts below are what the sample data shows for **December 2026**.

## Before you start

1. Start SaralPay with `SAMPLE_DATA=1`. Start Docker Desktop and wait until http://localhost:8200 opens.
2. Sign in as `owner@example.com`. The password is `OWNER_PASSWORD` in `deploy/.env`. Do not show that file.
   The sign-in code arrives in the test inbox at http://localhost:8025.
3. Choose **December 2026** on the Pay run page. Imran should show a **Fix** note about his UAN.
4. Keep a second browser window signed in as `accountant@example.com` if you want to show roles.

## The script

| Time | Do | Say |
| --- | --- | --- |
| 0:00 | Open **Dashboard** | "Small firms run payroll in Excel. SaralPay works out the month and explains every rupee." Net pay is ₹1,81,184 for four people |
| 0:40 | Open **Pay run**. Select Ravi's **EPF**, ₹3,000 | "Each amount shows its base, rate and rule. EPF stops at the ₹25,000 ceiling" |
| 1:20 | Change the month to **September 2026**, and select Ravi's EPF, ₹2,360 | "The ceiling rose on 17 September, so that month is worked out day by day, the way EPFO's own FAQ does it" |
| 2:00 | Go back to **December**. Select **PT, LWF** for Ravi, then for Asha | "These are Maharashtra's. Ravi pays ₹200 Profession Tax. Asha pays none, because women pay only above ₹25,000. Everyone pays ₹25 to the Labour Welfare Fund in June and December" |
| 2:40 | Select Neha's **Income tax**, ₹7,345 | "It estimates her whole year: ₹13,65,000 after the standard deduction, so ₹88,140 of tax. ₹58,760 was deducted before December, and the rest is spread over four months" |
| 3:20 | Point to Imran's notes | "It stops mistakes. His UAN is missing, so this month cannot be approved" |
| 3:40 | Type `100000000003` as his UAN and press Enter. Select **Mark approved** | "Now the amounts are locked. The accountant can prepare a pay run, but only the owner can approve it" |
| 4:20 | Open **Payslips** and choose Ravi | "This is the State's Form V, with the reasons below it" |
| 4:50 | Open **Registers** and choose the wage register | "Form IV, as Maharashtra's 2026 rules ask, ready to print" |
| 5:20 | Open **Dashboard**. Download the ZIP, then the bank list | "The EPF and ESIC files, the payment list, and what is due to the government by which date" |
| 6:00 | Open **Salary check**. Enter basic 15000, HRA 15000, and clear the special allowance | "Half the salary is HRA, so the 50% rule adds ₹957.50 to wages. EPF is ₹1,915, not ₹1,800" |

## If there is time: someone leaves

On **Set up**, edit Ravi: joined 1 January 2020, last working day 31 December 2026. Open **Final settlement** for December 2026,
choose **Resigned** and enter 10 days of leave. Gratuity is ₹1,21,154: seven years × 15/26 × ₹30,000. Afterwards, clear both
dates in Set up, or Ravi will be missing from January.

## Be honest about

- We checked the rules against official sources where we could. No accountant has checked them.
- The EPF and ESIC files have not been tried on the portals.
- SaralPay works out TDS, but the quarterly statement and Form 130 are made on the tax portal.
- Final settlement leaves out notice pay and retrenchment compensation. Other States are not built. SaralPay does not move money.
- It runs on this computer only. Hosting it needs HTTPS. See [security.md](security.md).

## Likely questions

**Why not use Excel?** A sheet does not know that a rule changed on 17 September, and anyone can change a paid month.

**What if the law changes?** Rates are dated records in `saralpay_engine/rules/`. Old months keep their old rules.

**How do you know it is right?** Each rule names its source, and the automatic tests include EPFO's own worked example.

**Is employee data safe?** Aadhaar, PAN and bank numbers are encrypted, full numbers are for the owner only, and each
download of them is recorded. See [security.md](security.md) for what is left to do.

## Put it back

On **Pay run**, select **Return to draft**. Do not mark it paid, because paid is final. In **Set up**, edit Imran and clear his UAN.
