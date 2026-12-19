
import os
import sys

from pyspark.sql import SparkSession
from pyspark.sql.functions import (
    col,
    sum,
    avg,
    trim,
    regexp_replace,
    to_date
)

# Configuration du chemin Python pour Spark
os.environ["PYSPARK_PYTHON"] = sys.executable
os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable

# 1. Création de la session Spark
spark = (
    SparkSession.builder
    .appName("AnalyseVentesBoulangerie")
    .master("local[*]")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("ERROR")

# 2. Chargement du fichier CSV
df = (
    spark.read
    .option("header", True)
    .option("inferSchema", True)
    .csv("data/bakery_sales.csv")
)

print("\n===== STRUCTURE DU DATASET =====")
df.printSchema()

print("\n===== PREMIERES LIGNES =====")
df.show(5, truncate=False)

print("\nNombre total de lignes :", df.count())

# 3. Suppression de la colonne inutile
df = df.drop("Unnamed: 0", "_c0")

# 4. Nettoyage des données
df = df.withColumn(
    "Quantity",
    col("Quantity").cast("double")
)

df = df.withColumn(
    "unit_price",
    regexp_replace(col("unit_price"), "€", "")
)

df = df.withColumn(
    "unit_price",
    regexp_replace(trim(col("unit_price")), ",", ".")
)

df = df.withColumn(
    "unit_price",
    col("unit_price").cast("double")
)

df = df.withColumn(
    "date",
    to_date(col("date").cast("string"), "yyyy-MM-dd")
)

df = df.filter(
    col("article").isNotNull()
    & col("date").isNotNull()
    & col("Quantity").isNotNull()
    & col("unit_price").isNotNull()
)

# 5. Calcul du chiffre d'affaires
df = df.withColumn(
    "chiffre_affaires",
    col("Quantity") * col("unit_price")
)

print("\n===== DONNEES NETTOYEES =====")
df.show(5, truncate=False)

# 6. Analyse des quantités par produit
ventes_produits = (
    df.groupBy("article")
    .agg(
        sum("Quantity").alias("quantite_totale"),
        sum("chiffre_affaires").alias("chiffre_affaires_total"),
        avg("unit_price").alias("prix_moyen")
    )
    .orderBy(col("quantite_totale").desc())
)

print("\n===== TOP 10 DES PRODUITS LES PLUS VENDUS =====")
ventes_produits.show(10, truncate=False)

# 7. Analyse des ventes par jour
ventes_journalieres = (
    df.groupBy("date")
    .agg(
        sum("Quantity").alias("quantite_totale")
    )
    .orderBy("date")
)

print("\n===== VENTES JOURNALIERES =====")
ventes_journalieres.show(10)

# Fermeture de Spark
spark.stop()
