# Compacte le disque virtuel WSL (ext4.vhdx) pour rendre a Windows l'espace libere.
param([string[]]$Vhdx)
$log = Join-Path $PSScriptRoot "..\logs\05_compactage_wsl.log"

# 1. Partie non-admin : trouver le(s) fichier(s) ext4.vhdx d'Ubuntu
if (-not $Vhdx) {
    $liste = @()
    Get-ChildItem "HKCU:\Software\Microsoft\Windows\CurrentVersion\Lxss" -ErrorAction SilentlyContinue | ForEach-Object {
        $p = Get-ItemProperty $_.PSPath
        if ($p.DistributionName -like "*Ubuntu*") {
            $f = Join-Path ($p.BasePath -replace '^\\\\\?\\','') "ext4.vhdx"
            if (Test-Path $f) { $liste += $f }
        }
    }
    if ($liste.Count -eq 0) { "ERREUR : aucun ext4.vhdx Ubuntu trouve" | Tee-Object $log; Read-Host "Entree pour fermer"; exit 1 }
    $arg = "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Vhdx " + (($liste | ForEach-Object { "`"$_`"" }) -join ",")
    Start-Process powershell -Verb RunAs -ArgumentList $arg
    exit 0
}

# 2. Partie admin : arret de WSL puis compactage
Start-Transcript -Path $log -Force | Out-Null
"Arret de WSL..."
wsl --shutdown
Start-Sleep -Seconds 5
foreach ($f in $Vhdx) {
    $avant = (Get-Item $f).Length
    "Fichier : $f"
    "Taille avant : {0:N2} Go" -f ($avant / 1GB)
    $script = Join-Path $env:TEMP "compact_wsl.txt"
    @("select vdisk file=`"$f`"", "attach vdisk readonly", "compact vdisk", "detach vdisk", "exit") | Set-Content -Path $script -Encoding ASCII
    diskpart /s $script
    $apres = (Get-Item $f).Length
    "Taille apres : {0:N2} Go" -f ($apres / 1GB)
    "Espace rendu a Windows : {0:N2} Go" -f (($avant - $apres) / 1GB)
}
"TERMINE"
Stop-Transcript | Out-Null
Read-Host "Termine. Appuie sur Entree pour fermer"
