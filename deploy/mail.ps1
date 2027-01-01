# Connects SaralPay to a real mailbox. Run it yourself: it asks for the mailbox's password, tests it, then saves it in deploy\.env.
$ErrorActionPreference = 'Stop'
$env:Path += ';C:\Program Files\Docker\Docker\resources\bin'
Set-Location $PSScriptRoot
if (-not (Test-Path .env)) { throw 'Run setup.ps1 first.' }

'Invitations, password links and sign-in codes will be sent from this mailbox.'
'For Gmail, turn on 2-Step Verification, then make an app password at https://myaccount.google.com/apppasswords'
''
$sender = (Read-Host 'Email address to send from').Trim()
if ($sender -notmatch '^[^@\s'']+@[^@\s'']+\.[^@\s'']+$') { throw 'That is not an email address.' }
$gmail = $sender -match '@gmail\.com$'
$usual = if ($gmail) { 'smtp.gmail.com' } else { '' }
$server = (Read-Host "Mail server$(if ($usual) { " (press Enter for $usual)" })").Trim()
if (-not $server) { $server = $usual }
if ($server -notmatch '^[A-Za-z0-9.-]+$') { throw 'Enter the mail server your provider gives, such as smtp.example.com.' }
$port = (Read-Host 'Port, 587 or 465 (press Enter for 587)').Trim()
if (-not $port) { $port = '587' }
if ($port -notin '587', '465') { throw 'The port must be 587 or 465.' }
$login = (Read-Host "Login (press Enter for $sender)").Trim()
if (-not $login) { $login = $sender }
if ($login -match "['\s]") { throw 'The login cannot contain spaces or a single quote.' }
$typed = Read-Host 'Password or app password (hidden)' -AsSecureString
$password = (New-Object Net.NetworkCredential('', $typed)).Password
if ($server -eq 'smtp.gmail.com') { $password = $password -replace '\s', '' }  # Google shows it in groups of four
if (-not $password -or $password -match "['\r\n]") { throw 'The password cannot be empty or contain a single quote.' }
$to = (Read-Host "Send a test email to (press Enter for $sender)").Trim()
if (-not $to) { $to = $sender }

'Sending a test email...'
$OutputEncoding = New-Object Text.UTF8Encoding $false
@{ server = $server; port = $port; login = $login; password = $password; sender = $sender; to = $to } | ConvertTo-Json -Compress |
    docker compose exec -T web env/bin/python apps/saralpay/saralpay/mail_check.py
if ($LASTEXITCODE) { throw 'Nothing was changed. Check the details above and run this again.' }

# Single quotes stop Docker from reading a $ in the password as a variable
$new = [ordered]@{
    COMPOSE_PROFILES = ''; MAIL_SERVER = $server; MAIL_PORT = $port; MAIL_LOGIN = "'$login'"; MAIL_PASS = "'$password'"; MAIL_FROM = $sender
}
$lines = [Collections.Generic.List[string]]@(Get-Content .env | Where-Object { ($_ -split '=', 2)[0] -notin @($new.Keys) })
foreach ($key in $new.Keys) { $lines.Add("$key=$($new[$key])") }
[IO.File]::WriteAllLines("$PSScriptRoot\.env", $lines)

docker compose up --detach
if ($LASTEXITCODE) { throw 'SaralPay did not restart. See: docker compose logs setup' }
docker compose --profile inbox rm --stop --force inbox
''
"Done. Check $to for the test email. SaralPay now sends real email."
'Earlier invitations went to the test inbox: on the People page, select Send again for each.'
'Sign-in codes now go to real addresses. If yours cannot receive email, sign in as Administrator (ADMIN_PASSWORD in deploy\.env).'
