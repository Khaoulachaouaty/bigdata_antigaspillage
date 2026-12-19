"""
01_ingestion_parquet.py — Ingestion et nettoyage des ventes (remplace HDFS).

Ce que fait ce script :
  1. lit le fichier brut data/Bakery_sales.csv avec Spark ;
  2. nettoie les données (prix "0,90 €" -> 0.90, quantités négatives = retours supprimées) ;
  3. ajoute des colonnes utiles (chiffre d'affaires, année, mois, jour de la semaine) ;
  4. enregistre le résultat dans le data lake local au format Parquet,
     partitionné par année et par mois : lake/ventes_nettoyees/annee=2021/mois=1/...
  5. compare la taille du CSV et du Parquet (argument pour le choix du Parquet).

Lancement (terminal Ubuntu/WSL, à la racine du projet, venv activé) :
    python bigdata/01_ingestion_parquet.py
"""

from pyspark.sql import functions as F

from commun import creer_spark, CSV_BRUT, VENTES_NETTOYEES, taille_dossier

spark = creer_spark("AntiGaspillage-01-Ingestion")

# 1. Lecture du CSV brut (toutes les colonnes en texte pour maîtriser le nettoyage)
brut = spark.read.option("header", True).csv(CSV_BRUT)
nb_initial = brut.count()
print("\n===== 1. INGESTION =====")
print("Lignes dans le CSV brut :", nb_initial)

# 2. Nettoyage
#    - la 1re colonne sans nom (_c0) est un ancien index pandas : inutile
#    - unit_price "0,90 €" -> on garde chiffres et virgule, puis virgule -> point
ventes = (
    brut.drop("_c0")
    .withColumn("date", F.to_date("date", "yyyy-MM-dd"))
    .withColumn("article", F.trim(F.col("article")))
    .withColumn("Quantity", F.col("Quantity").cast("double"))
    .withColumn("ticket_number", F.col("ticket_number").cast("double").cast("long"))
    .withColumn(
        "unit_price",
        F.regexp_replace(F.regexp_replace("unit_price", r"[^0-9,]", ""), ",", ".").cast("double"),
    )
    .filter(
        F.col("date").isNotNull()
        & F.col("article").isNotNull()
        & F.col("Quantity").isNotNull()
        & F.col("unit_price").isNotNull()
    )
    .filter((F.col("Quantity") > 0) & (F.col("unit_price") >= 0))   # retours/annulations exclus
)

# 3. Colonnes calculées
ventes = (
    ventes
    .withColumn("chiffre_affaires", F.round(F.col("Quantity") * F.col("unit_price"), 2))
    .withColumn("annee", F.year("date"))
    .withColumn("mois", F.month("date"))
    .withColumn("jour_semaine", F.date_format("date", "EEEE"))
)

nb_final = ventes.count()
print("Lignes après nettoyage   :", nb_final)
print("Lignes supprimées        :", nb_initial - nb_final, "(quantité <= 0 ou valeur manquante)")

periode = ventes.agg(F.min("date").alias("debut"), F.max("date").alias("fin"),
                     F.countDistinct("date").alias("jours_ouverts"),
                     F.countDistinct("article").alias("nb_produits")).first()
print(f"Période : du {periode['debut']} au {periode['fin']}"
      f" — {periode['jours_ouverts']} jours d'ouverture, {periode['nb_produits']} produits")

print("\nAperçu des données nettoyées :")
ventes.show(5, truncate=False)

# 4. Écriture dans le data lake local (Parquet partitionné)
(
    ventes.write
    .mode("overwrite")
    .partitionBy("annee", "mois")
    .parquet(VENTES_NETTOYEES)
)

# 5. Comparaison des tailles
t_csv = taille_dossier(CSV_BRUT)
t_parquet = taille_dossier(VENTES_NETTOYEES)
print("\n===== STOCKAGE =====")
print(f"CSV brut        : {t_csv / 1e6:.2f} Mo")
print(f"Parquet (lake)  : {t_parquet / 1e6:.2f} Mo")
print(f"Gain de place   : {100 * (1 - t_parquet / t_csv):.0f} %")
print("Données enregistrées dans :", VENTES_NETTOYEES)

spark.stop()
