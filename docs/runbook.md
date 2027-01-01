# Runbook

What to do when something goes wrong, for whoever runs SaralPay. Run the commands from the `deploy` folder.

## Is it working?

    docker compose ps                # web and db should say "healthy"
    docker compose logs --tail 50 web

`http://localhost:8200/api/method/saralpay.api.health` answers `ok`, or an error when the database or Redis is down.
Once SaralPay is hosted, point an uptime monitor at it so that someone is told. Nobody is told automatically yet.

The admin's dashboard warns about recent errors, a backup more than two days old and people waiting for approval.
Errors are in Frappe's Error Log: sign in as `Administrator` and open `/desk/error-log`.

## Common problems

| What you see | Try |
| --- | --- |
| The page does not open | Start Docker Desktop, then `docker compose start` |
| "Cannot reach SaralPay" or error pages | `docker compose restart web`. If the database is down, `docker compose up --detach` |
| Broken after an update | Go back to the last good version in Git and run `setup.ps1`. If the data is damaged too, restore a backup |
| No sign-in code arrives | Check spam, then the mail settings in `.env`. See below to get in meanwhile |
| The disk is full | Free some space first. Do not delete anything inside Docker's own folder |

**Locked out because email is broken.** `Administrator` signs in without a code. To turn codes off for everyone until
email works, and on again afterwards:

    docker compose exec web bench --site payroll execute frappe.twofactor.disable
    docker compose exec web bench --site payroll execute saralpay.install.open_sign_up

## Backups

The `backup` service makes one a day, whenever the computer is on, and keeps 14 days of them in `BACKUP_DIR`.

- `data` has the database. Names, dates of birth and pay in it can be read by anyone who has the file.
- `keys` has the key that opens bank, PAN and Aadhaar numbers. **Copy it somewhere else, apart from `data`.**

Copy both off this computer regularly. A backup on the same disk does not survive the disk.

    docker compose exec backup saralpay-backup now     # before an update or a risky change
    docker compose exec backup saralpay-backup test    # restores into a spare database, checks it, drops it

Run the test once a month. It changes nothing in the live data.

**Restoring replaces everything saved since that backup.** Make a new backup first, then use a name from `data`
without `-database.sql.gz`:

    docker compose exec backup saralpay-backup restore 20270101_162020-payroll

On 1 January 2027 we deleted every employee and the key on a test copy, and restored both in 46 seconds.

## If data may have leaked

1. Stop access: `docker compose stop proxy`. Keep the logs, and do not delete anything.
2. Note what happened, when, and whose data. Frappe's Access Log and Activity Log show who signed in and downloaded files.
3. Turn off the accounts involved on the People page, and change the passwords.
4. Tell the firm's owner at once. They decide with a lawyer whom to inform and how soon, including under the DPDP Act.
5. Fix the cause before starting `proxy` again.

## Afterwards

Write half a page within a week, without blame:

- What happened, who was affected, and for how long
- How we found out, and how we could have known sooner
- The cause, and what we changed so it does not happen again
