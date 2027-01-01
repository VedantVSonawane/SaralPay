# Security and privacy check

Done on 1 January 2027 on the local demo, by reading the code, trying to get past the limits as an accountant and a
guest, and checking the packages. This was our own check, not an independent penetration test.

## Protected

| Risk | How SaralPay handles it |
| --- | --- |
| Someone without an account | Every call checks the role. Sign-up is off |
| An accountant approving or paying | Only an admin can approve, reopen or mark paid, including through Frappe's own API |
| Approved amounts being changed | Inputs, amounts and bank details are locked at approval. Paid is final |
| Pay redirected to another account | The dashboard names anyone whose bank details changed since the last paid month |
| Aadhaar, PAN and bank numbers leaking | Stored encrypted. Screens and payslips show only the last four characters. Full numbers appear only in the admin's bank list, income tax worksheet and employee register |
| Downloads nobody knows about | Taking out payslips and filing files, the bank list, the income tax worksheet or the employee register is recorded with the person and time, in Frappe's Access Log |
| Forged requests from another site | Saving needs a token from the signed-in page |
| Code hidden in a name | Text is escaped in payslips and registers, which open in a frame that cannot run scripts |
| Guessed passwords | Setup creates random ones. Five wrong tries lock the account for a while |
| A computer left signed in | The session ends after 12 hours without activity |
| Access from the network | SaralPay answers only on this computer. The database has no open port |
| Secrets on GitHub | `deploy/.env` is ignored by Git. The published files and history were searched for its passwords |

## Fixed in this check

- Accountants could export employee records in bulk through Frappe's list pages. They no longer can.
- Sessions lasted a week, and ten wrong passwords were allowed. They are now 12 hours and five.
- Downloads of full bank and identity numbers left no record.
- A changed bank account was not pointed out before paying.

## Known package problems

Frappe 16.69.1 was the latest release when checked. It brings packages with published problems that had
no usable fix. Build with a newer `FRAPPE_VERSION` in `deploy/Containerfile` when one comes out.

| Package | Problem | Effect here |
| --- | --- | --- |
| orjson 3.11.9 | Three memory and key-collision flaws | Used by Frappe to read and write JSON. No fixed version has been released |
| pdfkit 1.0.0 | Can be made to write files when given unsafe HTML | SaralPay does not make PDFs on the server |
| Pillow 13.0.0 | One recent flaw | SaralPay does not accept pictures, but Frappe's own pages do |
| echarts, postcss-selector-parser | Two moderate flaws | In the build tools only. Neither is in the screens people open |

Check again with `npm audit` in `ui` and `pip-audit` on the image.

## Before real employee data

1. **Use HTTPS.** Needed as soon as anyone opens SaralPay from another computer. Without it, passwords travel unprotected.
2. **Turn on two-step sign-in** for admins, in Frappe's System Settings.
3. **Do not load the demo.** Set `LOAD_DEMO=0` and give each person their own sign-in.
4. **Protect backups.** Names, dates of birth and pay in them are readable. Encrypt each copy, and keep the site's
   `encryption_key` somewhere else. Anyone with both can read every bank and Aadhaar number.
5. **Limit Frappe's System Manager role.** It can read full numbers and change any setting.
6. **Privacy law (DPDP Act, 2023).** Tell employees what is stored and why, decide who answers their requests, and plan
   what to do after a leak. Ask a lawyer which duties apply and from when.
7. **Delete on time.** Wage records are kept for five years. SaralPay does not delete old records yet.
8. **Ask only for what is needed.** Aadhaar and PAN are optional.
