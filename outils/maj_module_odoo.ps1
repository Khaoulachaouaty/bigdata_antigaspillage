# Met a jour le module anti_gaspillage dans la base admin (odoo-bin -u). Ecrit par Claude.
param([switch]$Admin)
$projet = Split-Path $PSScriptRoot -Parent
if (-not $Admin) {
    Start-Process powershell -Verb RunAs -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Admin"
    exit 0
}
$log = Join-Path $projet "logs\15_maj_module_odoo.log"
$logOdoo = Join-Path $projet "logs\15_odoo_detail.log"
Start-Transcript -Path $log -Force | Out-Null
$base = "C:\Program Files\Odoo 17.0.20231103"
$conf = Join-Path $base "server\odoo.conf"
$py   = Join-Path $base "python\python.exe"
$bin  = Join-Path $base "server\odoo-bin"
try {
    "Arret d'Odoo..."
    Stop-Service -Name "odoo-server-17.0" -Force
    Start-Sleep -Seconds 3
    "Mise a jour du module anti_gaspillage dans la base admin..."
    & $py $bin -c $conf -d admin -u anti_gaspillage --stop-after-init --logfile $logOdoo
    "Code retour : $LASTEXITCODE"
    Select-String -Path $logOdoo -Pattern "ERROR|CRITICAL|anti_gaspillage" | Select-Object -Last 12 | ForEach-Object { $_.Line }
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
