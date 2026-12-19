@echo off
chcp 65001 >nul
echo Chargement des donnees Odoo 2026 dans Kibana (2 a 4 minutes). GARDE CETTE FENETRE OUVERTE a la fin.
wsl -u root -e bash /mnt/c/Users/khaou/Desktop/projet-anti-gaspillage/outils/elk/charger_odoo_kibana.sh
pause
