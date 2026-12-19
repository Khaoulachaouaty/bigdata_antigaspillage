# Repartit les Traditional Baguettes en lots avec peremption (base admin). Ecrit par Claude.
param([switch]$Admin)
$projet = Split-Path $PSScriptRoot -Parent
if (-not $Admin) {
    Start-Process powershell -Verb RunAs -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Admin"
    exit 0
}
$log = Join-Path $projet "logs\09_lots_odoo.log"
$sortie = Join-Path $projet "logs\09_lots_odoo_detail.log"
Start-Transcript -Path $log -Force | Out-Null
$base = "C:\Program Files\Odoo 17.0.20231103"
$conf = Join-Path $base "server\odoo.conf"
$py   = Join-Path $base "python\python.exe"
$bin  = Join-Path $base "server\odoo-bin"
$script = Join-Path $PSScriptRoot "lots_bag.py"
$svc = Get-Service -Name "odoo-server-17.0"
try {
    "Arret d'Odoo..."
    Stop-Service -Name $svc.Name -Force
    Start-Sleep -Seconds 3
    $env:PYTHONIOENCODING = "utf-8"
    $tmp = Join-Path $env:TEMP "lots_odoo.cmd"
    $ligne = "`"$py`" `"$bin`" shell -c `"$conf`" -d admin --no-http --log-level=warn < `"$script`" > `"$sortie`" 2>&1"
    Set-Content -Path $tmp -Value @("@echo off", $ligne) -Encoding ASCII
    "Commande : $ligne"
    & cmd.exe /c $tmp
    Get-Content $sortie -Encoding UTF8 | Where-Object { $_ -notmatch 'DeprecationWarning|pkg_resources' }
} catch {
    "ERREUR : $_"
} finally {
    "`nRedemarrage d'Odoo..."
    Start-Service -Name $svc.Name
    for ($k = 0; $k -lt 30; $k++) {
        try { Invoke-WebRequest "http://localhost:8069/web/login" -UseBasicParsing -TimeoutSec 3 | Out-Null; "Odoo repond sur http://localhost:8069"; break } catch { Start-Sleep -Seconds 2 }
    }
    "TERMINE"
    Stop-Transcript | Out-Null
}
Read-Host "Termine. Appuie sur Entree pour fermer"
