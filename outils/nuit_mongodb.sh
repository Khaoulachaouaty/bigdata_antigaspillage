#!/bin/bash
# Démarre MongoDB (port 27018) et garde Ubuntu actif 20 minutes pour la boucle du soir. Écrit par Claude.
pgrep -x mongod >/dev/null || runuser -u mongodb -- mongod -f /etc/mongod.conf --port 27018 --fork >/dev/null
sleep 1200
