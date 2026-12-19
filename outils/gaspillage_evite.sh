#!/bin/bash
# Lance le script Spark 09 (gaspillage évité). Lancé par MESURER_GASPILLAGE.bat. Écrit par Claude.
PROJET=/mnt/c/Users/khaou/Desktop/projet-anti-gaspillage
pgrep -x mongod >/dev/null || runuser -u mongodb -- mongod -f /etc/mongod.conf --port 27018 --fork >/dev/null
runuser -l khaoula -c "cd $PROJET && ~/spark-venv/bin/python bigdata/09_gaspillage_evite.py 2>&1 | grep -vE 'WARN|log4j|setLogLevel|Picked up|netlib'" | tee "$PROJET/logs/20_gaspillage_evite.log"
