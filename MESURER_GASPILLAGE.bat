@echo off
chcp 65001 >nul
echo Mesure du gaspillage evite (Spark, 1 a 2 minutes)...
wsl -u root -e bash /mnt/c/Users/khaou/Desktop/projet-anti-gaspillage/outils/gaspillage_evite.sh
echo.
echo Termine. Ensuite : KIBANA_ODOO.bat pour l afficher dans Kibana.
pause
