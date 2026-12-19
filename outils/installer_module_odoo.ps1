# Installe le module anti_gaspillage dans Odoo 17 (Windows). Ecrit par Claude.
param([switch]$Admin)
$projet = Split-Path $PSScriptRoot -Parent
if (-not $Admin) {
    Start-Process powershell -Verb RunAs -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Admin"
    exit 0
}
$log = Join-Path $projet "logs\08_installation_module_odoo.log"
$logOdoo = Join-Path $projet "logs\08_odoo_detail.log"
Start-Transcript -Path $log -Force | Out-Null
try {
    $base = "C:\Program Files\Odoo 17.0.20231103"
    $conf = Join-Path $base "server\odoo.conf"
    $py   = Join-Path $base "python\python.exe"
    $bin  = Join-Path $base "server\odoo-bin"
    foreach ($f in @($conf, $py, $bin)) { "{0} : {1}" -f $f, (Test-Path $f) }
    if (-not ((Test-Path $conf) -and (Test-Path $py) -and (Test-Path $bin))) { throw "Fichiers Odoo introuvables" }

    "`n===== 1. addons_path ====="
    $lignes = Get-Content $conf
    $lignes | Where-Object { $_ -match '^\s*(addons_path|data_dir|db_name|logfile|http_port|xmlrpc_port)\s*=' }
    $idx = -1
    for ($i = 0; $i -lt $lignes.Count; $i++) { if ($lignes[$i] -match '^\s*addons_path\s*=') { $idx = $i } }
    if ($idx -ge 0 -and $lignes[$idx] -notmatch 'odoo_custom_addons') {
        Copy-Item $conf "$conf.avant_anti_gaspillage" -Force
        $lignes[$idx] = $lignes[$idx].TrimEnd() + ",C:\odoo_custom_addons"
        Set-Content -Path $conf -Value $lignes -Encoding ASCII
        "addons_path modifie (sauvegarde : odoo.conf.avant_anti_gaspillage)"
    } elseif ($idx -lt 0) {
        Copy-Item $conf "$conf.avant_anti_gaspillage" -Force
        $j = [array]::IndexOf($lignes, ($lignes | Where-Object { $_ -match '^\[options\]' } | Select-Object -First 1))
        $nouv = "addons_path = $base\server\odoo\addons,C:\odoo_custom_addons"
        $lignes = $lignes[0..$j] + $nouv + $lignes[($j+1)..($lignes.Count-1)]
        Set-Content -Path $conf -Value $lignes -Encoding ASCII
        "addons_path ajoute : $nouv"
    } else { "addons_path contient deja C:\odoo_custom_addons" }

    "`n===== 2. pymongo dans le Python d'Odoo ====="
    & $py -m pip --version 2>&1
    if ($LASTEXITCODE -ne 0) { & $py -m ensurepip 2>&1 }
    & $py -m pip install --disable-pip-version-check -q pymongo 2>&1
    & $py -c "import pymongo; print('pymongo', pymongo.version)" 2>&1

    "`n===== 3. Base(s) de donnees ====="
    $corps = '{"jsonrpc":"2.0","method":"call","params":{}}'
    $bases = (Invoke-RestMethod -Uri "http://localhost:8069/web/database/list" -Method Post -ContentType "application/json" -Body $corps).result
    "Bases trouvees : $($bases -join ', ')"
    function Lire-Conf($cle, $defaut) {
        $l = $lignes | Where-Object { $_ -match "^\s*$cle\s*=" } | Select-Object -First 1
        if ($l) { $v = ($l -split '=', 2)[1].Trim(); if ($v -and $v -ne 'False') { return $v } }
        return $defaut
    }
    $psql = Join-Path $base "PostgreSQL\bin\psql.exe"
    $env:PGPASSWORD = Lire-Conf 'db_password' ''
    $pgUser = Lire-Conf 'db_user' 'openpg'
    $pgHost = Lire-Conf 'db_host' 'localhost'
    $pgPort = Lire-Conf 'db_port' '5432'
    $sql = "SELECT (SELECT count(*) FROM product_product WHERE default_code='BAG-001') || ';' || (SELECT count(*) FROM sale_order WHERE name='S00001') || ';' || (SELECT count(*) FROM mrp_production WHERE name='WH/MO/00002');"
    $candidates = @()
    foreach ($b in @($bases)) {
        $r = & $psql -h $pgHost -p $pgPort -U $pgUser -d $b -t -A -c $sql 2>&1
        "Base '$b' -> BAG-001;S00001;WH/MO/00002 = $r   (lecture seule)"
        if ("$r" -match '^[1-9]\d*;[1-9]\d*;') { $candidates += $b }
    }
    if ($candidates.Count -ne 1) { throw "Base a choisir impossible automatiquement (candidates : $($candidates -join ', ')). Prevenir Claude." }
    $db = $candidates[0]
    "Base choisie : $db"

    "`n===== 4. Service Odoo ====="
    $svc = Get-CimInstance Win32_Service | Where-Object { $_.Name -like "*odoo*" } | Select-Object -First 1
    "Service : $($svc.Name)  compte : $($svc.StartName)"
    $extra = @()
    if (-not ($lignes -match '^\s*data_dir\s*=') -and $svc.StartName -eq 'LocalSystem') {
        $extra = @("--data-dir", "$env:windir\System32\config\systemprofile\AppData\Local\OpenERP S.A.\Odoo")
    }
    Stop-Service -Name $svc.Name -Force
    Start-Sleep -Seconds 3

    "`n===== 5. Installation du module dans la base '$db' ====="
    & $py $bin -c $conf -d $db -i anti_gaspillage --stop-after-init --logfile $logOdoo @extra
    "Code retour : $LASTEXITCODE"
    Select-String -Path $logOdoo -Pattern "ERROR|CRITICAL|anti_gaspillage" | Select-Object -Last 15 | ForEach-Object { $_.Line }

    "`n===== 6. Redemarrage d'Odoo ====="
    Start-Service -Name $svc.Name
    for ($k = 0; $k -lt 30; $k++) {
        try { Invoke-WebRequest "http://localhost:8069/web/login" -UseBasicParsing -TimeoutSec 3 | Out-Null; "Odoo repond sur http://localhost:8069"; break } catch { Start-Sleep -Seconds 2 }
    }
    "TERMINE"
} catch {
    "ERREUR : $_"
    try { if ($svc) { Start-Service -Name $svc.Name } } catch {}
}
Stop-Transcript | Out-Null
Read-Host "Termine. Appuie sur Entree pour fermer"
