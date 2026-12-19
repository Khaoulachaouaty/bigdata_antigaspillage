@echo off
chcp 65001 >nul
echo Demarrage de Elasticsearch + Kibana. GARDE CETTE FENETRE OUVERTE pendant la demo.
start "" cmd /c "timeout /t 60 >nul & start http://localhost:5601/app/dashboards"
wsl -u root -e bash /mnt/c/Users/khaou/Desktop/projet-anti-gaspillage/outils/elk/demarrer_elk.sh
pause
