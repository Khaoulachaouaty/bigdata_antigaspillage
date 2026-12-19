#!/bin/bash
# Boucle Odoo -> MongoDB -> Spark -> MongoDB : lance le script 08. Lancé par BOUCLE_BIGDATA.bat. Écrit par Claude.
PROJET=/mnt/c/Users/khaou/Desktop/projet-anti-gaspillage
exec > >(tee "$PROJET/logs/17_boucle_bigdata.log") 2>&1
if ! pgrep -x mongod >/dev/null; then
  echo "MongoDB n'est pas demarre : lance d'abord DEMARRER_MONGODB.bat"; exit 1
fi
runuser -l khaoula -c "cd $PROJET && ~/spark-venv/bin/python bigdata/08_boucle_odoo.py 2>&1 | grep -vE 'WARN|log4j|setLogLevel|Picked up|netlib'"
