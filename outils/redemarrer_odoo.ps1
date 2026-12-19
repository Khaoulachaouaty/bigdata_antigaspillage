# Redemarre le service Odoo pour charger le code Python modifie du module. Ecrit par Claude.
param([switch]$Admin)
if (-not $Admin) {
    Start-Process powershell -Verb RunAs -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Admin"
    exit 0
}
"Redemarrage du service odoo-server-17.0..."
Restart-Service -Name "odoo-server-17.0" -Force
for ($k = 0; $k -lt 40; $k++) {
    try { Invoke-WebRequest "http://localhost:8069/web/login" -UseBasicParsing -TimeoutSec 3 | Out-Null; "Odoo repond sur http://localhost:8069"; break } catch { Start-Sleep -Seconds 2 }
}
Read-Host "Termine. Appuie sur Entree pour fermer"
