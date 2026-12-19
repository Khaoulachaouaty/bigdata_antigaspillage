#!/bin/bash
# Fonctions communes ELK (démarrage, chargement Logstash, vues Kibana). Écrit par Claude.
PROJET=/mnt/c/Users/khaou/Desktop/projet-anti-gaspillage
ELK=$PROJET/outils/elk
ES=http://localhost:9200
KB=http://localhost:5601
INDEX="ag-ventes ag-previsions ag-recommandations ag-metriques ag-regularite ag-erreurs"

demarrer_elasticsearch() {
  if ! curl -s "$ES" >/dev/null; then
    echo "Demarrage d'Elasticsearch..."
    mkdir -p /var/log/elasticsearch /var/lib/elasticsearch
    chown -R elasticsearch:elasticsearch /var/log/elasticsearch /var/lib/elasticsearch
    runuser -u elasticsearch -- env ES_PATH_CONF=/etc/elasticsearch \
      /usr/share/elasticsearch/bin/elasticsearch -d -p /tmp/elasticsearch.pid
  fi
  for i in $(seq 1 90); do
    s=$(curl -s "$ES/_cluster/health" | grep -o '"status":"[a-z]*"')
    [ -n "$s" ] && { echo "Elasticsearch pret ($s)"; curl -s "$ES" | grep '"number"'; return 0; }
    sleep 2
  done
  echo "ECHEC : Elasticsearch ne repond pas. Fin du journal :"
  tail -30 /var/log/elasticsearch/anti-gaspillage.log
  return 1
}

demarrer_kibana() {
  if ! curl -s "$KB/api/status" | grep -q '"level":"available"'; then
    if ! pgrep -u kibana -f kibana >/dev/null; then
      echo "Demarrage de Kibana (1 a 3 minutes au premier lancement)..."
      mkdir -p /var/log/kibana /var/lib/kibana; chown -R kibana:kibana /var/log/kibana /var/lib/kibana
      runuser -u kibana -- env KBN_PATH_CONF=/etc/kibana \
        nohup /usr/share/kibana/bin/kibana > /var/log/kibana/kibana.stdout.log 2>&1 &
    fi
  fi
  for i in $(seq 1 120); do
    curl -s "$KB/api/status" | grep -q '"level":"available"' && { echo "Kibana pret : $KB"; return 0; }
    sleep 3
  done
  echo "ECHEC : Kibana ne repond pas. Fin du journal :"
  tail -30 /var/log/kibana/kibana.stdout.log
  return 1
}

charger_donnees() {
  # Modele d'index : textes = mots-cles (agregations Kibana), 1 shard, 0 replica (un seul PC)
  curl -s -X PUT "$ES/_index_template/anti-gaspillage" -H 'Content-Type: application/json' -d '{
    "index_patterns": ["ag-*"],
    "template": {
      "settings": { "number_of_shards": 1, "number_of_replicas": 0 },
      "mappings": {
        "dynamic_templates": [ { "textes": { "match_mapping_type": "string", "mapping": { "type": "keyword" } } } ],
        "properties": { "@timestamp": { "type": "date" }, "ticket_number": { "type": "long" } }
      }
    }
  }'; echo
  for i in $INDEX; do curl -s -o /dev/null -X DELETE "$ES/$i"; done     # rechargement propre
  echo "Logstash lit les CSV (2 a 5 minutes)..."
  mkdir -p /var/lib/logstash /var/log/logstash; chown -R logstash:logstash /var/lib/logstash /var/log/logstash
  runuser -u logstash -- /usr/share/logstash/bin/logstash --path.settings /etc/logstash \
      --path.data /var/lib/logstash -f "$ELK/pipeline_anti_gaspillage.conf" --log.level warn \
      > "$PROJET/logs/11_logstash.log" 2>&1
  code=$?
  grep -E "ERROR|FATAL|Exception" "$PROJET/logs/11_logstash.log" | head -15
  curl -s -X POST "$ES/ag-*/_refresh" >/dev/null
  echo "Documents par index :"
  curl -s "$ES/_cat/indices/ag-*?v&h=index,docs.count,store.size&s=index"
  [ $code -eq 0 ] || { echo "ECHEC Logstash (code $code) - voir logs/11_logstash.log"; return 1; }
}

creer_vues_kibana() {
  creer_vue() {  # id, titre, champ temps (optionnel)
    local temps=""; [ -n "$3" ] && temps=", \"timeFieldName\": \"$3\""
    curl -s -o /dev/null -w "  vue $1 : HTTP %{http_code}\n" -X POST "$KB/api/data_views/data_view" \
      -H 'kbn-xsrf: true' -H 'Content-Type: application/json' \
      -d "{\"override\": true, \"data_view\": {\"id\": \"$1\", \"title\": \"$1\", \"name\": \"$2\"$temps}}"
  }
  creer_vue ag-ventes "Ventes (Logstash)" "@timestamp"
  creer_vue ag-previsions "Previsions MLlib (periode de test)" "@timestamp"
  creer_vue ag-recommandations "Recommandations J+1"
  creer_vue ag-metriques "Performances des modeles"
  creer_vue ag-regularite "Produits reguliers"
  creer_vue ag-erreurs "Erreur par produit"
}

garder_actif() {
  echo
  echo "ELK fonctionne : Kibana sur $KB  —  GARDE CETTE FENETRE OUVERTE (la fermer arrete ELK)."
  while curl -s "$ES" >/dev/null; do sleep 10; done
  echo "Elasticsearch s'est arrete. Fin du journal :"; tail -20 /var/log/elasticsearch/anti-gaspillage.log
}
