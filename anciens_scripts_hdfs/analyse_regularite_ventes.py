
from pyspark.sql import SparkSession
from pyspark.sql.functions import (
    col, min, max, avg, stddev_pop, count,
    sum, when, lit, sequence, explode,
    coalesce, round, datediff, to_date
)

spark = SparkSession.builder \
    .appName("AntiGaspillage-RegulariteVentes") \
    .master("local[*]") \
    .getOrCreate()

spark.sparkContext.setLogLevel("WARN")

# 1. Lire les ventes quotidiennes depuis HDFS
df = spark.read \
    .option("header", True) \
    .option("inferSchema", True) \
    .csv("hdfs://localhost:9000/anti-gaspillage/output/ventes_par_produit_date")

df = df.withColumn("date", to_date(col("date"))) \
       .withColumn("quantite_vendue", col("quantite_vendue").cast("double"))

# 2. Déterminer la période d'activité de chaque produit
bornes = df.groupBy("article").agg(
    min("date").alias("premiere_vente"),
    max("date").alias("derniere_vente")
)

# 3. Créer les jours entre la première et la dernière vente
calendrier = bornes.withColumn(
    "date",
    explode(sequence(col("premiere_vente"), col("derniere_vente")))
).select("article", "date")

# 4. Ajouter les jours sans vente avec une quantité égale à zéro
ventes_completes = calendrier.join(
    df.select("article", "date", "quantite_vendue"),
    ["article", "date"],
    "left"
).withColumn(
    "quantite_vendue",
    coalesce(col("quantite_vendue"), lit(0.0))
)

# 5. Calculer les indicateurs de régularité
regularite = ventes_completes.groupBy("article").agg(
    round(avg("quantite_vendue"), 2).alias("moyenne_quotidienne"),
    round(stddev_pop("quantite_vendue"), 2).alias("ecart_type"),
    min("quantite_vendue").alias("quantite_min"),
    max("quantite_vendue").alias("quantite_max"),
    count("*").alias("jours_observes"),
    sum(when(col("quantite_vendue") == 0, 1).otherwise(0))
        .alias("jours_sans_vente")
)

# 6. Calculer le coefficient de variation
regularite = regularite.withColumn(
    "coefficient_variation",
    when(
        col("moyenne_quotidienne") > 0,
        round(col("ecart_type") / col("moyenne_quotidienne"), 2)
    ).otherwise(None)
)

print("\n===== REGULARITE DES VENTES PAR PRODUIT =====")

regularite.orderBy(
    col("coefficient_variation").desc_nulls_last()
).show(20, truncate=False)

# 7. Enregistrer dans HDFS
regularite.write \
    .mode("overwrite") \
    .option("header", True) \
    .csv("hdfs://localhost:9000/anti-gaspillage/output/analyse_regularite")

print("\nRésultats enregistrés dans HDFS.")

spark.stop()
