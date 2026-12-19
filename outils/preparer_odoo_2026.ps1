# Met a jour le module puis cree les ventes 2026 rejouees (base admin). Ecrit par Claude.
param([switch]$Admin)
$projet = Split-Path $PSScriptRoot -Parent
if (-not $Admin) {
    Start-Process powershell -Verb RunAs -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Admin"
    exit 0
}
$log = Join-Path $projet "logs\16_preparer_odoo_2026.log"
$logOdoo = Join-Path $projet "logs\16_odoo_maj.log"
$sortie = Join-Path $projet "logs\16_donnees_2026.log"
Start-Transcript -Path $log -Force | Out-Null
$base = "C:\Program Files\Odoo 17.0.20231103"
$conf = Join-Path $base "server\odoo.conf"
$py   = Join-Path $base "python\python.exe"
$bin  = Join-Path $base "server\odoo-bin"
$script = Join-Path $PSScriptRoot "seed_odoo_2026.py"
try {
    "Arret d'Odoo..."
    Stop-Service -Name "odoo-server-17.0" -Force
    Start-Sleep -Seconds 3
    "1. Mise a jour du module anti_gaspillage..."
    & $py $bin -c $conf -d admin -u anti_gaspillage --stop-after-init --logfile $logOdoo
    "Code retour : $LASTEXITCODE"
    Select-String -Path $logOdoo -Pattern "ERROR|CRITICAL" | Select-Object -Last 8 | ForEach-Object { $_.Line }
    "2. Creation des ventes 2026 (rejouees depuis le dataset)..."
    $env:PYTHONIOENCODING = "utf-8"
    $tmp = Join-Path $env:TEMP "donnees_2026.cmd"
    $ligne = "`"$py`" `"$bin`" shell -c `"$conf`" -d admin --no-http --log-level=warn < `"$script`" > `"$sortie`" 2>&1"
    Set-Content -Path $tmp -Value @("@echo off", $ligne) -Encoding ASCII
    & cmd.exe /c $tmp
    Get-Content $sortie -Encoding UTF8 | Where-Object { $_ -notmatch 'DeprecationWarning|pkg_resources|^\s*$' } | Select-Object -Last 20
} catch {
    "ERREUR : $_"
} finally {
    "`nRedemarrage d'Odoo..."
    Start-Service -Name "odoo-server-17.0"
    for ($k = 0; $k -lt 40; $k++) {
        try { Invoke-WebRequest "http://localhost:8069/web/login" -UseBasicParsing -TimeoutSec 3 | Out-Null; "Odoo repond sur http://localhost:8069"; break } catch { Start-Sleep -Seconds 2 }
    }
    "TERMINE"
    Stop-Transcript | Out-Null
}
Read-Host "Termine. Appuie sur Entree pour fermer"
