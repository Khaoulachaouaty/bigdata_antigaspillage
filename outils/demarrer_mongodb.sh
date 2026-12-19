#!/bin/bash
# Démarre MongoDB (WSL, port 27018) et affiche la cause en cas d'échec. Lancé par DEMARRER_MONGODB.bat.
PROJET=/mnt/c/Users/khaou/Desktop/projet-anti-gaspillage
exec > >(tee "$PROJET/logs/14_mongodb.log") 2>&1
echo "Processus mongod deja actifs :"; pgrep -a mongod || echo "  aucun"
echo; echo "Demarrage de MongoDB sur le port 27018..."
if runuser -u mongodb -- mongod -f /etc/mongod.conf --port 27018 --fork; then
  sleep 2
  echo; echo "Ports en ecoute :"; ss -ltn | grep -E "27017|27018"
  mongosh --port 27018 --quiet anti_gaspillage --eval 'print("Documents dans recommandations :", db.recommandations.countDocuments())'
  echo; echo "MongoDB fonctionne. GARDE CETTE FENETRE OUVERTE pendant la demo."
  while pgrep -x mongod >/dev/null; do sleep 5; done
  echo "MongoDB s'est arrete."
else
  echo; echo "ECHEC du demarrage. Fin du journal MongoDB :"
  tail -40 /var/log/mongodb/mongod.log
  echo; echo "Droits des dossiers :"
  ls -ld /var/lib/mongodb /var/log/mongodb; ls -la /tmp/mongodb-*.sock 2>/dev/null
fi
