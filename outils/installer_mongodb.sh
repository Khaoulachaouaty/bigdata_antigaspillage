#!/bin/bash
# Installe MongoDB 8.0 dans Ubuntu/WSL, installe pymongo, puis exporte les résultats Big Data.
# Lancé en root par INSTALLER_MONGODB.bat.
PROJET=/mnt/c/Users/khaou/Desktop/projet-anti-gaspillage
UTILISATEUR=khaoula
exec > >(tee "$PROJET/logs/06_installation_mongodb.log") 2>&1
set -e
export DEBIAN_FRONTEND=noninteractive

echo "===== ESPACE AVANT ====="; df -h / | tail -1

echo; echo "===== 1. INSTALLATION DE MONGODB 8.0 ====="
if ! command -v mongod >/dev/null; then
  apt-get update -qq
  apt-get install -y -qq gnupg curl >/dev/null
  curl -fsSL https://www.mongodb.org/static/pgp/server-8.0.asc | gpg --batch --yes -o /usr/share/keyrings/mongodb-server-8.0.gpg --dearmor
  echo "deb [ arch=amd64,arm64 signed-by=/usr/share/keyrings/mongodb-server-8.0.gpg ] https://repo.mongodb.org/apt/ubuntu noble/mongodb-org/8.0 multiverse" > /etc/apt/sources.list.d/mongodb-org-8.0.list
  apt-get update -qq
  apt-get install -y -qq mongodb-org-server mongodb-mongosh >/dev/null
  apt-get clean
fi
mongod --version | head -1
echo "mongosh $(mongosh --version)"

echo; echo "===== 2. DEMARRAGE DE MONGODB ====="
if ! pgrep -f "mongod.*27018" >/dev/null; then
  runuser -u mongodb -- mongod -f /etc/mongod.conf --port 27018 --fork
fi
sleep 2
mongosh --port 27018 --quiet --eval 'db.runCommand({ping:1})'

echo; echo "===== 3. PYMONGO DANS ~/spark-venv ====="
runuser -l "$UTILISATEUR" -c "~/spark-venv/bin/python -m pip install -q pymongo && ~/spark-venv/bin/python -c 'import pymongo; print(\"pymongo\", pymongo.version)'"

echo; echo "===== 4. EXPORT DES RESULTATS VERS MONGODB ====="
runuser -l "$UTILISATEUR" -c "cd $PROJET && unset SPARK_DIST_CLASSPATH HADOOP_HOME; ~/spark-venv/bin/python bigdata/05_export_mongodb.py 2>&1 | grep -vE 'WARN|log4j|setLogLevel|Picked up|netlib'"

echo; echo "===== 5. VERIFICATION AVEC MONGOSH ====="
mongosh --port 27018 --quiet anti_gaspillage --eval 'db.getCollectionNames().sort().forEach(c => print(c.padEnd(24), db[c].countDocuments()))'

echo; echo "===== ESPACE APRES ====="; df -h / | tail -1
echo "===== TERMINE ====="
