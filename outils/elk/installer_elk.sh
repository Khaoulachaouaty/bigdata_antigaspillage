#!/bin/bash
# Installe ELK 8.x (Elasticsearch, Logstash, Kibana) dans Ubuntu/WSL, puis charge les données.
# Lancé en root par INSTALLER_ELK.bat. Écrit par Claude.
PROJET=/mnt/c/Users/khaou/Desktop/projet-anti-gaspillage
ELK=$PROJET/outils/elk
exec > >(tee "$PROJET/logs/11_elk.log") 2>&1
export DEBIAN_FRONTEND=noninteractive
source "$ELK/elk_commun.sh"

echo "===== ESPACE AVANT ====="; df -h / | tail -1

echo; echo "===== 1. INSTALLATION (depot officiel Elastic 8.x) ====="
if ! dpkg -s elasticsearch kibana logstash >/dev/null 2>&1; then
  apt-get update -qq && apt-get install -y -qq apt-transport-https gnupg curl >/dev/null
  curl -fsSL https://artifacts.elastic.co/GPG-KEY-elasticsearch | gpg --batch --yes --dearmor -o /usr/share/keyrings/elasticsearch-keyring.gpg
  echo "deb [signed-by=/usr/share/keyrings/elasticsearch-keyring.gpg] https://artifacts.elastic.co/packages/8.x/apt stable main" > /etc/apt/sources.list.d/elastic-8.x.list
  apt-get update -qq
  echo "Telechargement et installation (2 a 10 minutes selon la connexion)..."
  apt-get install -y -qq elasticsearch kibana logstash >/dev/null 2>&1 || { echo "ECHEC apt-get install"; exit 1; }
  apt-get clean
fi
dpkg -s elasticsearch kibana logstash 2>/dev/null | grep -E "^(Package|Version)"

echo; echo "===== 2. CONFIGURATION (un seul PC, localhost, memoire limitee) ====="
cat > /etc/elasticsearch/elasticsearch.yml <<'YML'
cluster.name: anti-gaspillage
node.name: noeud-1
path.data: /var/lib/elasticsearch
path.logs: /var/log/elasticsearch
network.host: 127.0.0.1
http.port: 9200
discovery.type: single-node
# Demo locale : pas d'authentification (accessible uniquement depuis ce PC)
xpack.security.enabled: false
xpack.security.enrollment.enabled: false
xpack.security.http.ssl.enabled: false
xpack.security.transport.ssl.enabled: false
xpack.ml.enabled: false
YML
printf -- '-Xms512m\n-Xmx512m\n' > /etc/elasticsearch/jvm.options.d/memoire.options
# secrets TLS generes automatiquement a l'installation : inutiles sans TLS
for k in $(/usr/share/elasticsearch/bin/elasticsearch-keystore list 2>/dev/null | grep '^xpack.security'); do
  /usr/share/elasticsearch/bin/elasticsearch-keystore remove "$k"
done

cat > /etc/kibana/kibana.yml <<'YML'
server.host: "localhost"
server.port: 5601
server.name: "kibana-anti-gaspillage"
elasticsearch.hosts: ["http://localhost:9200"]
i18n.locale: "fr-FR"
telemetry.optIn: false
telemetry.allowChangingOptInStatus: false
logging.root.level: warn
YML
grep -q "max-old-space-size" /etc/kibana/node.options || echo "--max-old-space-size=800" >> /etc/kibana/node.options

sed -i -E 's/^-Xms[0-9]+[mg]$/-Xms384m/; s/^-Xmx[0-9]+[mg]$/-Xmx512m/' /etc/logstash/jvm.options
grep -E "^-Xm[sx]" /etc/logstash/jvm.options
echo "Configuration OK"

echo; echo "===== 3. DEMARRAGE ELASTICSEARCH + KIBANA ====="
demarrer_elasticsearch || exit 1
demarrer_kibana || exit 1

echo; echo "===== 4. CHARGEMENT DES DONNEES AVEC LOGSTASH ====="
charger_donnees || exit 1

echo; echo "===== 5. VUES DE DONNEES KIBANA ====="
creer_vues_kibana

echo; echo "===== ESPACE APRES ====="; df -h / | tail -1
echo "===== TERMINE ====="
garder_actif
