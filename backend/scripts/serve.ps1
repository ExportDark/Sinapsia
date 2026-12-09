# Starts the API so the phone can reach it (same Wi-Fi, or the PC sharing internet through the Windows hotspot).
# Run from backend/:  .\scripts\serve.ps1            (Ctrl+C stops it)
# It does not change the firewall: if the rule is missing it prints the command to run once as administrator.

$Port = 8000

Write-Host ""
Write-Host "URLs para el celular (Ajustes > URL del backend, o 'Buscar la PC automaticamente'):"
$adapters = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" -and $_.PrefixOrigin -ne "WellKnown" }
foreach ($a in $adapters) {
    $note = if ($a.IPAddress -eq "192.168.137.1") { "  <- punto de acceso de Windows (la PC comparte internet)" } else { "" }
    Write-Host ("  http://{0}:{1}   [{2}]{3}" -f $a.IPAddress, $Port, $a.InterfaceAlias, $note)
}
if (-not $adapters) { Write-Host "  (no hay red activa: conecta la PC a una Wi-Fi o enciende el punto de acceso)" }

$rule = Get-NetFirewallRule -DisplayName "Sinapsia API" -ErrorAction SilentlyContinue
if (-not $rule) {
    Write-Host ""
    Write-Host "Falta la regla de firewall para el puerto $Port. Corre esto una vez en PowerShell como administrador:"
    Write-Host "  New-NetFirewallRule -DisplayName `"Sinapsia API`" -Direction Inbound -Protocol TCP -LocalPort $Port -Action Allow -Profile Any"
}
Write-Host ""

$venv = Join-Path $PSScriptRoot "..\.venv\Scripts\python.exe"
if (Test-Path $venv) { $python = $venv } else { $python = "python" }
& $python -m uvicorn app.main:app --host 0.0.0.0 --port $Port
