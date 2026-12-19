
from pyspark.sql import SparkSession
from pyspark.sql.functions import (
    col, sum, avg, round, regexp_replace, to_date
)

# 1. Création de la session Spark
spark = SparkSession.builder \
    .appName("AntiGaspillage-AnalyseVentes") \
    .master("local[*]") \
    .getOrCreate()

spark.sparkContext.setLogLevel("WARN")

print("\n===== DEBUT DU TRAITEMENT =====")

# 2. Lecture des données depuis HDFS
df = spark.read \
    .option("header", True) \
    .option("inferSchema", True) \
    .csv("hdfs://localhost:9000/anti-gaspillage/input/bakery_sales.csv")

print("Nombre de lignes initial :", df.count())

# 3. Suppression de l'ancienne colonne d'index
df = df.drop("_c0")

# 4. Nettoyage des colonnes
df = df.withColumn(
    "Quantity",
    col("Quantity").cast("double")
)

df = df.withColumn(
    "unit_price",
    regexp_replace(
        regexp_replace(col("unit_price"), " €", ""),
        ",", "."
    ).cast("double")
)

df = df.withColumn("date", to_date(col("date"), "yyyy-MM-dd"))

# 5. Suppression des données invalides
df = df.filter(
    col("date").isNotNull() &
    col("article").isNotNull() &
    col("Quantity").isNotNull() &
    col("unit_price").isNotNull()
)

df = df.filter(
    (col("Quantity") > 0) &
    (col("unit_price") >= 0)
)

print("Nombre de lignes après nettoyage :", df.count())

# 6. Calcul du chiffre d'affaires
df = df.withColumn(
    "chiffre_affaires",
    col("Quantity") * col("unit_price")
)

# 7. Analyse par produit
ventes_produit = df.groupBy("article").agg(
    sum("Quantity").alias("quantite_totale"),
    round(sum("chiffre_affaires"), 2).alias("chiffre_affaires"),
    round(avg("unit_price"), 2).alias("prix_moyen")
)

print("\n===== VENTES PAR PRODUIT =====")

ventes_produit.orderBy(
    col("quantite_totale").desc()
).show(20, truncate=False)

# 8. Sauvegarde des résultats dans HDFS
ventes_produit.write \
    .mode("overwrite") \
    .option("header", True) \
    .csv("hdfs://localhost:9000/anti-gaspillage/output/ventes_par_produit")

print("\nRésultats enregistrés dans HDFS.")

spark.stop()
