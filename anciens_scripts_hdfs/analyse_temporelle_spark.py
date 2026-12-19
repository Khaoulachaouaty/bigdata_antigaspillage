
import os
import sys

from pyspark.sql import SparkSession
from pyspark.sql.functions import (
    col,
    sum,
    avg,
    dayofweek,
    date_format,
    round
)

os.environ["PYSPARK_PYTHON"] = sys.executable
os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable

spark = (
    SparkSession.builder
    .appName("AnalyseTemporelle")
    .master("local[*]")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("ERROR")

# Charger les ventes
df = (
    spark.read
    .option("header", True)
    .option("inferSchema", True)
    .csv("data/bakery_sales.csv")
)

# Supprimer la colonne d'index
df = df.drop("_c0", "Unnamed: 0")

# Préparer les quantités et les dates
df = df.withColumn("Quantity", col("Quantity").cast("double"))

# Calculer les ventes totales par date
ventes_journalieres = (
    df.groupBy("date")
    .agg(sum("Quantity").alias("quantite_totale"))
)

# Analyse par jour de la semaine
ventes_journalieres = ventes_journalieres.withColumn(
    "jour_semaine",
    dayofweek(col("date"))
)

ventes_semaine = (
    ventes_journalieres
    .groupBy("jour_semaine")
    .agg(
        round(avg("quantite_totale"), 2).alias("moyenne_ventes"),
        sum("quantite_totale").alias("total_ventes")
    )
    .orderBy("jour_semaine")
)

print("\n===== VENTES PAR JOUR DE LA SEMAINE =====")
print("1 = Dimanche, 2 = Lundi, ..., 7 = Samedi")
ventes_semaine.show()

# Analyse par mois
ventes_mois = (
    df.withColumn(
        "mois",
        date_format(col("date"), "yyyy-MM")
    )
    .groupBy("mois")
    .agg(
        sum("Quantity").alias("quantite_totale")
    )
    .orderBy("mois")
)

print("\n===== VENTES PAR MOIS =====")
ventes_mois.show(20)

spark.stop()
