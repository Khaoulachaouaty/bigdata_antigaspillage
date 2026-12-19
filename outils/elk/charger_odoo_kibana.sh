#!/bin/bash
# Charge les données Odoo 2026 (ventes + recommandations) dans Elasticsearch. Lancé par KIBANA_ODOO.bat. Écrit par Claude.
PROJET=/mnt/c/Users/khaou/Desktop/projet-anti-gaspillage
exec > >(tee "$PROJET/logs/18_kibana_odoo.log") 2>&1
source "$PROJET/outils/elk/elk_commun.sh"
for f in ventes_odoo_par_jour.csv recommandations_odoo.csv gaspillage_evite.csv gaspillage_synthese.csv; do
  [ -f "$PROJET/resultats/$f" ] || { echo "Fichier manquant : resultats/$f -> lance d'abord BOUCLE_BIGDATA.bat et MESURER_GASPILLAGE.bat"; exit 1; }
done
demarrer_elasticsearch || exit 1
demarrer_kibana || exit 1
for i in ag-ventes-odoo ag-reco-odoo ag-gaspillage ag-gaspillage-synthese; do curl -s -o /dev/null -X DELETE "$ES/$i"; done
runuser -u logstash -- /usr/share/logstash/bin/logstash --path.settings /etc/logstash \
    --path.data /var/lib/logstash -f "$ELK/pipeline_odoo.conf" --log.level warn \
    > "$PROJET/logs/18_logstash_odoo.log" 2>&1 || { echo "ECHEC Logstash"; tail -20 "$PROJET/logs/18_logstash_odoo.log"; exit 1; }
curl -s -X POST "$ES/ag-*-odoo/_refresh" >/dev/null
curl -s -X POST "$ES/ag-gaspillage*/_refresh" >/dev/null
curl -s "$ES/_cat/indices/ag-*-odoo,ag-gaspillage*?v&h=index,docs.count"
garder_actif
