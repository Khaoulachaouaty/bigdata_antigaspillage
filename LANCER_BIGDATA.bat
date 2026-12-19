@echo off
chcp 65001 >nul
echo Etape Big Data en cours (suppression Hadoop + scripts Spark). Patiente 3 a 5 minutes...
wsl -e bash /mnt/c/Users/khaou/Desktop/projet-anti-gaspillage/outils/etape_bigdata.sh
echo.
echo Termine. Tu peux fermer cette fenetre et prevenir Claude.
pause
