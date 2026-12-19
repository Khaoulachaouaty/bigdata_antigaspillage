@echo off
chcp 65001 >nul
echo Simulateur Kibana : calcul des scenarios (Spark) puis chargement (Logstash). 2 a 5 minutes.
echo A la fin, GARDE CETTE FENETRE OUVERTE : elle fait tourner Kibana.
wsl -u root -e bash /mnt/c/Users/khaou/Desktop/projet-anti-gaspillage/outils/elk/charger_simulateur.sh
pause
