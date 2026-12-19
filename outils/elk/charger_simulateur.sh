#!/bin/bash
# Calcule les scénarios (Spark) et les charge dans Elasticsearch (Logstash). Lancé par SIMULATEUR_KIBANA.bat.
PROJET=/mnt/c/Users/khaou/Desktop/projet-anti-gaspillage
exec > >(tee "$PROJET/logs/13_simulateur_kibana.log") 2>&1
source "$PROJET/outils/elk/elk_commun.sh"

echo "===== 1. SCENARIOS AVEC SPARK ====="
runuser -l khaoula -c "cd $PROJET && ~/spark-venv/bin/python bigdata/07_scenarios_simulateur.py 2>&1 | grep -vE 'WARN|log4j|setLogLevel|Picked up|netlib'" || exit 1

echo; echo "===== 2. ELASTICSEARCH + KIBANA ====="
demarrer_elasticsearch || exit 1
demarrer_kibana || exit 1

echo; echo "===== 3. CHARGEMENT LOGSTASH -> index ag-simulateur ====="
curl -s -o /dev/null -X DELETE "$ES/ag-simulateur"
runuser -u logstash -- /usr/share/logstash/bin/logstash --path.settings /etc/logstash \
    --path.data /var/lib/logstash -f "$ELK/pipeline_simulateur.conf" --log.level warn \
    > "$PROJET/logs/13_logstash_simulateur.log" 2>&1 || { echo "ECHEC Logstash"; tail -20 "$PROJET/logs/13_logstash_simulateur.log"; exit 1; }
curl -s -X POST "$ES/ag-simulateur/_refresh" >/dev/null
curl -s "$ES/_cat/indices/ag-simulateur?v&h=index,docs.count"
garder_actif
