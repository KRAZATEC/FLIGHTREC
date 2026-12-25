# Requires the local flightrec-check image and Docker Compose. No published ports.
$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $true
$name = "fr-assurance-" + [guid]::NewGuid().ToString('N')
$argsList = @("compose","-p",$name,"-f","$PSScriptRoot/compose.assurance.yaml")
$old = $env:FR_FIXTURE_PASSWORD
$env:FR_FIXTURE_PASSWORD = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
try {
    docker @argsList up -d --wait --wait-timeout 150 database
    docker @argsList up -d check proxy
    docker @argsList exec -T proxy nginx -t
    docker @argsList exec -T database cat /keys/cert /edge/cert | docker @argsList exec -T check .venv/bin/python -I tests/integration/profile_smoke.py
    docker @argsList exec -T database bash /recovery-test.sh
} finally {
    try { docker @argsList down --timeout 5 --volumes }
    finally { $env:FR_FIXTURE_PASSWORD = $old }
}
