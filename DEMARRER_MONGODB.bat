@echo off
chcp 65001 >nul
echo Demarrage de MongoDB (port 27018). GARDE CETTE FENETRE OUVERTE pendant la demo.
wsl -u root -e bash /mnt/c/Users/khaou/Desktop/projet-anti-gaspillage/outils/demarrer_mongodb.sh
pause
