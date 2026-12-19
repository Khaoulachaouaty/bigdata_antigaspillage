
import os
import sys

from pyspark.sql import SparkSession
from pyspark.sql.functions import col, sum, round

os.environ["PYSPARK_PYTHON"] = sys.executable
os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable

spark = (
    SparkSession.builder
    .appName("VentesParProduitEtDate")
    .master("local[*]")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("ERROR")

# Charger le dataset
df = (
    spark.read
    .option("header", True)
    .option("inferSchema", True)
    .csv("data/bakery_sales.csv")
)

# Nettoyer les colonnes inutiles
df = df.drop("_c0", "Unnamed: 0")

# Convertir la quantité en nombre
df = df.withColumn(
    "Quantity",
    col("Quantity").cast("double")
)

# Regrouper les ventes par date et par produit
ventes = (
    df.groupBy("date", "article")
    .agg(
        sum("Quantity").alias("quantite_vendue")
    )
    .orderBy("date", "article")
)

print("\n===== QUANTITE VENDUE PAR PRODUIT ET PAR DATE =====")
ventes.show(20, truncate=False)

print("\nNombre de lignes :", ventes.count())

# Enregistrer le résultat
ventes.write.mode("overwrite").option("header", True).csv(
    "data/ventes_par_produit_date"
)

print("\nDataset enregistré avec succès.")

spark.stop()
