@echo off
chcp 65001 >nul
echo Boucle Odoo -^> Big Data : prevision avec les donnees et le stock d Odoo (1 a 2 minutes)...
wsl -u root -e bash /mnt/c/Users/khaou/Desktop/projet-anti-gaspillage/outils/boucle_bigdata.sh
echo.
echo Termine. Dans Odoo : Previsions Big Data -^> 2. Importer depuis MongoDB
pause
