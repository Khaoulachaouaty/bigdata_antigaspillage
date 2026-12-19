# Partie Big Data — Anti-gaspillage alimentaire

## Architecture (sans Hadoop / HDFS)

```
data/Bakery_sales.csv (14,7 Mo, 234 005 lignes)
        │  01_ingestion_parquet.py  (Spark : nettoyage)
        ▼
lake/ventes_nettoyees/   ← data lake local, format Parquet partitionné (annee/mois)
        │  02_analyses_spark.py     (Spark SQL : agrégations, régularité)
        ▼
lake/analyses/  +  resultats/*.csv
        │  03_prevision_mllib.py    (Spark MLlib : Random Forest vs GBT vs référence)
        ▼
modeles/modele_prevision  +  lake/previsions/  +  resultats/graphiques/*.png
        │  04_recommandations.py    (prévision J+1, quantité à préparer, réduction)
        ▼
resultats/recommandations.csv
        │  (étapes suivantes)
        ▼
MongoDB (stockage NoSQL des prévisions)  →  Odoo (module anti_gaspillage, XML-RPC)
                                         →  Tableau de bord Streamlit
```

## Choix des technologies

| Besoin | Technologie retenue | Pourquoi elle | Pourquoi pas les autres |
|---|---|---|---|
| Stockage des données historiques | **Data lake local en Apache Parquet** | Format colonnaire compressé (CSV 14,7 Mo → ~2 Mo), schéma typé conservé, lecture native par Spark, partitionnement annee/mois = Spark ne lit que les partitions utiles. Aucun service à lancer. | **HDFS** : conçu pour répartir des téraoctets sur plusieurs machines ; sur un seul PC il n'apporte pas de parallélisme, impose NameNode + DataNode, une installation de plusieurs centaines de Mo et un dossier de blocs. Pour 15 Mo, coût > bénéfice. **CSV** : pas de types, pas de compression, lecture complète obligatoire. |
| Traitement distribué | **Apache Spark (PySpark 4.3, mode local[*])** | Moteur Big Data de référence, calcul en mémoire, parallélise sur tous les cœurs ; le même code tourne sur un cluster sans modification (il suffit de changer `master`). Spark SQL + DataFrames + MLlib dans un seul outil. | **Hadoop MapReduce** : écrit sur disque entre chaque étape, beaucoup plus lent et verbeux. **pandas** : une seule machine, un seul cœur, pas distribuable. **Dask/Polars** : moins standard, pas de bibliothèque ML distribuée intégrée. |
| Machine Learning | **Spark MLlib (Gradient-Boosted Trees, Random Forest)** | Intégré à Spark (pas de transfert de données), modèles d'arbres adaptés aux données tabulaires avec effets jour/mois/produit, donne l'importance des variables (explicable). | **Prophet / ARIMA** : un modèle par produit, non distribué. **TensorFlow / LSTM** : lourd, besoin de beaucoup plus de données, peu explicable. |
| Stockage des résultats (NoSQL) | **MongoDB** (étape suivante) | Base orientée documents : une recommandation = un document JSON (produit, date, prévision, quantité, réduction) ; schéma flexible ; installation légère sur un seul poste ; lecture simple depuis Python (Odoo, Streamlit). | **Cassandra** : conçue pour des écritures massives sur plusieurs nœuds, JVM lourde, modélisation par requête plus complexe — surdimensionnée pour quelques centaines de lignes par jour. |
| Streaming | **Pas de Kafka** | Les ventes sont analysées en traitement par lots (batch) une fois par jour : la recommandation se prépare la veille au soir. | **Kafka** n'est utile que pour des flux temps réel continus ; il ajouterait ZooKeeper/KRaft et des brokers sans gain fonctionnel ici. |
| Visualisation | **matplotlib** (graphiques du rapport) puis **Streamlit** (tableau de bord) | Python pur, gratuit, se lance en une commande. | **Power BI / Tableau** : licences, Windows uniquement, connexion aux résultats Spark moins directe. |
| Intégration ERP | **XML-RPC d'Odoo** (étape suivante) | API officielle d'Odoo, disponible sans module supplémentaire. | Écriture directe dans PostgreSQL : contourne les règles et droits d'Odoo. |

## Ordre d'exécution (terminal Ubuntu/WSL)

```bash
source ~/spark-venv/bin/activate
cd /mnt/c/Users/khaou/Desktop/projet-anti-gaspillage
python bigdata/01_ingestion_parquet.py
python bigdata/02_analyses_spark.py
python bigdata/03_prevision_mllib.py
python bigdata/04_recommandations.py
```

## Rôle des métriques

- **MAE** (erreur absolue moyenne) : en moyenne, de combien d'unités la prévision se trompe par jour et par produit.
- **RMSE** (racine de l'erreur quadratique moyenne) : comme la MAE mais pénalise davantage les grosses erreurs (une erreur de 100 baguettes coûte plus que dix erreurs de 10).
- La **référence naïve** (moyenne des 4 derniers mêmes jours de la semaine) sert de point de comparaison : un modèle ML n'a d'intérêt que s'il fait mieux qu'elle.
