# Boucle du soir : Odoo -> MongoDB -> Spark -> MongoDB -> Odoo, sans intervention. Ecrit par Claude.
# Lance chaque soir par la tache planifiee « Anti-gaspillage - boucle du soir ».
$projet = Split-Path $PSScriptRoot -Parent
$log = Join-Path $projet "logs\19_boucle_nuit.log"
Start-Transcript -Path $log -Force | Out-Null
$base = "C:\Program Files\Odoo 17.0.20231103"
$conf = Join-Path $base "server\odoo.conf"
$py   = Join-Path $base "python\python.exe"
$bin  = Join-Path $base "server\odoo-bin"
$env:PYTHONIOENCODING = "utf-8"
function Odoo-Shell($script, $sortie) {
    $tmp = Join-Path $env:TEMP "boucle_nuit_odoo.cmd"
    $ligne = "`"$py`" `"$bin`" shell -c `"$conf`" -d admin --no-http --log-level=warn --logfile `"$projet\logs\19_odoo_shell.log`" < `"$script`" > `"$sortie`" 2>&1"
    Set-Content -Path $tmp -Value @("@echo off", $ligne) -Encoding ASCII
    & cmd.exe /c $tmp
    Get-Content $sortie -Encoding UTF8 | Where-Object { $_ -match 'OK|Error|ERREUR|Traceback|joignable' }
}
try {
    "$(Get-Date -Format 'yyyy-MM-dd HH:mm') - 1. Demarrage de MongoDB (Ubuntu/WSL)"
    Start-Process wsl -ArgumentList "-u root -e bash /mnt/c/Users/khaou/Desktop/projet-anti-gaspillage/outils/nuit_mongodb.sh" -WindowStyle Hidden
    Start-Sleep -Seconds 20
    "$(Get-Date -Format 'HH:mm') - 2. Odoo -> MongoDB (stock et ventes)"
    Odoo-Shell (Join-Path $PSScriptRoot "nuit_odoo_export.py") (Join-Path $projet "logs\19_export.log")
    "$(Get-Date -Format 'HH:mm') - 3. Spark : prevision avec les donnees Odoo"
    & wsl -u root -e bash /mnt/c/Users/khaou/Desktop/projet-anti-gaspillage/outils/boucle_bigdata.sh 2>&1 | Select-Object -Last 14
    "$(Get-Date -Format 'HH:mm') - 4. MongoDB -> Odoo (recommandations)"
    Odoo-Shell (Join-Path $PSScriptRoot "nuit_odoo_import.py") (Join-Path $projet "logs\19_import.log")
    "$(Get-Date -Format 'HH:mm') - TERMINE"
} catch {
    "ERREUR : $_"
}
Stop-Transcript | Out-Null
