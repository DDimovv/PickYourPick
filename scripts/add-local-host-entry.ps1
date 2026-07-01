$ErrorActionPreference = "Stop"

$hostsPath = Join-Path $env:SystemRoot "System32\drivers\etc\hosts"
$entry = "127.0.0.1 pickyourpick.local"
$content = Get-Content -LiteralPath $hostsPath

if (-not ($content -match "(^|\s)pickyourpick\.local(\s|$)")) {
    Add-Content -LiteralPath $hostsPath -Value ("`r`n" + $entry)
}
