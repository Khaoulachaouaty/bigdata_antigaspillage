#!/bin/bash
# Démarre MongoDB (si besoin) puis le tableau de bord Streamlit. Lancé en root par LANCER_TABLEAU_DE_BORD.bat.
PROJET=/mnt/c/Users/khaou/Desktop/projet-anti-gaspillage
UTILISATEUR=khaoula
exec > >(tee "$PROJET/logs/07_tableau_de_bord.log") 2>&1
if ! pgrep -f "mongod.*27018" >/dev/null; then
  echo "Demarrage de MongoDB..."
  runuser -u mongodb -- mongod -f /etc/mongod.conf --port 27018 --fork
fi
runuser -l "$UTILISATEUR" -c "
  ~/spark-venv/bin/python -c 'import streamlit' 2>/dev/null || { echo 'Installation de Streamlit (premiere fois)...'; ~/spark-venv/bin/python -m pip install -q 'streamlit==1.68.0'; }
  cd $PROJET && echo 'Tableau de bord : http://localhost:8501  (GARDE CETTE FENETRE OUVERTE)' &&
  ~/spark-venv/bin/python -m streamlit run bigdata/06_tableau_de_bord.py --server.headless true --server.port 8501 --browser.gatherUsageStats false
"
