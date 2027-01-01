# Builds and starts SaralPay on this computer. Safe to run again after changing the code.
$ErrorActionPreference = 'Stop'
$env:Path += ';C:\Program Files\Docker\Docker\resources\bin'
Set-Location $PSScriptRoot

if (-not (Test-Path .env)) {
    function New-Password {
        $bytes = New-Object byte[] 18
        $random = [Security.Cryptography.RandomNumberGenerator]::Create()
        $random.GetBytes($bytes)
        [Convert]::ToBase64String($bytes).Replace('+', 'x').Replace('/', 'y')
    }
    $lines = Get-Content .env.example | ForEach-Object {
        if ($_ -match '^(\w+_PASSWORD)=$') { "$($Matches[1])=$(New-Password)" } else { $_ }
    }
    [IO.File]::WriteAllLines("$PSScriptRoot\.env", $lines)
    'Created deploy\.env with random passwords.'
}

# Names used before January 2027
$text = [IO.File]::ReadAllText("$PSScriptRoot\.env")
$renamed = $text -replace '(?m)^LOAD_DEMO=', 'SAMPLE_DATA=' -replace '(?m)^DEMO_(OWNER|ACCOUNTANT)_PASSWORD=', '$1_PASSWORD='
if ($renamed -ne $text) { [IO.File]::WriteAllText("$PSScriptRoot\.env", $renamed) }

# Docker cannot reliably read files synced by OneDrive, so build from a plain copy.
# To keep it off a full C: drive, set BUILD_DIR in .env, such as BUILD_DIR=D:\SaralPay-build
$chosen = Select-String -Path .env -Pattern '^BUILD_DIR=(.+)$'
$copy = if ($chosen) { $chosen.Matches[0].Groups[1].Value.Trim() } else { Join-Path ([IO.Path]::GetTempPath()) 'saralpay-build' }
foreach ($folder in 'saralpay_engine', 'frappe_app', 'ui', 'deploy') {
    robocopy "$PSScriptRoot\..\$folder" "$copy\$folder" /MIR /XD node_modules dist __pycache__ /XF .env /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "Could not copy $folder" }
}
Copy-Item "$PSScriptRoot\..\pyproject.toml", "$PSScriptRoot\..\README.md", "$PSScriptRoot\..\.dockerignore" $copy -Force
docker build --file "$copy\deploy\Containerfile" --tag saralpay:local $copy
if ($LASTEXITCODE) { throw 'The build failed. See the messages above.' }

docker compose up --detach
if ($LASTEXITCODE) { throw 'SaralPay did not start. See: docker compose logs setup' }
$port = (Select-String -Path .env -Pattern '^PORT=(\d+)').Matches[0].Groups[1].Value
"Open http://localhost:$port. To start, sign in as Administrator with ADMIN_PASSWORD from deploy\.env, then invite yourself on the People page."
if (Select-String -Path .env -Pattern '^MAIL_SERVER=inbox' -Quiet) { 'No real email is sent yet: everything goes to the test inbox at http://localhost:8025. To connect a mailbox, run deploy\mail.ps1.' }
