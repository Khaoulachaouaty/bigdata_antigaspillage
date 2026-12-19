# Cree la tache planifiee Windows « Anti-gaspillage - boucle du soir » (tous les jours a 21:00). Ecrit par Claude.
$script = Join-Path $PSScriptRoot "boucle_nuit.ps1"
$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$script`""
$declencheur = New-ScheduledTaskTrigger -Daily -At "21:00"
$reglages = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
Register-ScheduledTask -TaskName "Anti-gaspillage - boucle du soir" -Action $action -Trigger $declencheur `
    -Settings $reglages -Description "Odoo -> MongoDB -> Spark -> MongoDB -> Odoo (projet anti-gaspillage)" -Force | Out-Null
Get-ScheduledTask -TaskName "Anti-gaspillage - boucle du soir" | Select-Object TaskName, State | Format-Table -AutoSize
"Tache creee : tous les jours a 21:00 (si le PC est allume et ta session ouverte)."
""
"Premier lancement maintenant pour tester (1 a 3 minutes)..."
Start-ScheduledTask -TaskName "Anti-gaspillage - boucle du soir"
Start-Sleep -Seconds 10
while ((Get-ScheduledTask -TaskName "Anti-gaspillage - boucle du soir").State -eq "Running") { Start-Sleep -Seconds 5 }
"Test termine. Resultat dans logs\19_boucle_nuit.log :"
Get-Content (Join-Path (Split-Path $PSScriptRoot -Parent) "logs\19_boucle_nuit.log") | Select-Object -Skip 18
Read-Host "Appuie sur Entree pour fermer"
