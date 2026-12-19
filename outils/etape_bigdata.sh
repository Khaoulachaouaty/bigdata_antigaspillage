#!/bin/bash
# Étape Big Data : suppression de Hadoop/HDFS + exécution des scripts Spark.
# Lancé depuis Windows par LANCER_BIGDATA.bat (via WSL).
PROJET=/mnt/c/Users/khaou/Desktop/projet-anti-gaspillage
LOGS=$PROJET/logs
mkdir -p "$LOGS"
exec > >(tee "$LOGS/00_etape_bigdata.log") 2>&1

echo "===== ESPACE DISQUE WSL AVANT ====="
df -h "$HOME" | tail -1

echo; echo "===== 1. SUPPRESSION DE HADOOP / HDFS ====="
H="$HOME/hadoop-3.5.0"
DIRS="/tmp/hadoop-$USER"
if [ -d "$H" ]; then
  echo "Taille de Hadoop : $(du -sh "$H" | cut -f1)"
  "$H/sbin/stop-yarn.sh" 2>/dev/null
  "$H/sbin/stop-dfs.sh" 2>/dev/null
  VALS=$(grep -h -A2 -E "<name>(dfs.namenode.name.dir|dfs.datanode.data.dir|dfs.name.dir|dfs.data.dir|hadoop.tmp.dir|dfs.namenode.checkpoint.dir)</name>" "$H"/etc/hadoop/*-site.xml 2>/dev/null \
         | grep -o "<value>[^<]*</value>" | sed 's/<[^>]*>//g')
  for v in $(echo "$VALS" | tr ',' ' '); do
    v="${v#file://}"; v="${v//\$\{user.name\}/$USER}"
    case "$v" in *'${'*) continue;; esac
    DIRS="$DIRS $v"
  done
else
  echo "Dossier $H introuvable (déjà supprimé ?)"
fi
pkill -f org.apache.hadoop 2>/dev/null
for d in $DIRS "$H" "$HOME"/hadoop-3.5.0*.tar.gz; do
  case "$d" in
    "$HOME"|"$HOME/"|/tmp|/tmp/) continue;;
    "$HOME"/*|/tmp/*) if [ -e "$d" ]; then echo "Suppression : $d ($(du -sh "$d" 2>/dev/null | cut -f1))"; rm -rf "$d"; fi;;
    *) echo "IGNORÉ (hors home et /tmp, non supprimé) : $d";;
  esac
done

echo; echo "===== 2. NETTOYAGE DE ~/.bashrc ====="
if grep -qiE "hadoop|SPARK_DIST_CLASSPATH" "$HOME/.bashrc"; then
  cp "$HOME/.bashrc" "$HOME/.bashrc.avant_suppression_hadoop"
  echo "Lignes retirées :"; grep -inE "hadoop|SPARK_DIST_CLASSPATH" "$HOME/.bashrc"
  sed -i -E '/[Hh][Aa][Dd][Oo][Oo][Pp]|SPARK_DIST_CLASSPATH/d' "$HOME/.bashrc"
  echo "Sauvegarde : ~/.bashrc.avant_suppression_hadoop"
else
  echo "Aucune ligne Hadoop dans ~/.bashrc"
fi
unset HADOOP_HOME HADOOP_CONF_DIR SPARK_DIST_CLASSPATH

echo; echo "===== ESPACE DISQUE WSL APRES ====="
df -h "$HOME" | tail -1

echo; echo "===== 3. BIBLIOTHEQUES PYTHON ====="
PY="$HOME/spark-venv/bin/python"
"$PY" -m pip install -q "pandas>=2.2,<3" pyarrow matplotlib && echo "OK"
"$PY" -c "import pyspark, pandas, pyarrow, matplotlib; print('pyspark', pyspark.__version__, '| pandas', pandas.__version__)"
java -version 2>&1 | head -1

echo; echo "===== 4. SCRIPTS BIG DATA ====="
cd "$PROJET" || exit 1
for s in 01_ingestion_parquet 02_analyses_spark 03_prevision_mllib 04_recommandations; do
  echo; echo ">>> $s"
  "$PY" "bigdata/$s.py" > "$LOGS/$s.log" 2>&1
  code=$?
  grep -vE "WARN|log4j|setLogLevel|^Picked up|FutureWarning|require_minimum" "$LOGS/$s.log" | tail -40
  if [ $code -ne 0 ]; then echo "!!! ECHEC de $s (code $code) — voir logs/$s.log"; exit 1; fi
done
echo; echo "===== TERMINE ====="
