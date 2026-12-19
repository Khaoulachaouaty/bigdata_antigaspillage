@echo off
chcp 65001 >nul
echo Lancement du tableau de bord. La premiere fois, l installation prend 1 a 3 minutes.
echo GARDE CETTE FENETRE OUVERTE. Pour arreter : ferme la fenetre.
start "" cmd /c "timeout /t 25 >nul & start http://localhost:8501"
wsl -u root -e bash /mnt/c/Users/khaou/Desktop/projet-anti-gaspillage/outils/tableau_de_bord.sh
pause
