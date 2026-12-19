#!/bin/bash
# Démarre Elasticsearch + Kibana pour la démo (lancé par DEMARRER_ELK.bat). Écrit par Claude.
PROJET=/mnt/c/Users/khaou/Desktop/projet-anti-gaspillage
exec > >(tee "$PROJET/logs/12_demarrer_elk.log") 2>&1
source "$PROJET/outils/elk/elk_commun.sh"
demarrer_elasticsearch || exit 1
demarrer_kibana || exit 1
garder_actif
