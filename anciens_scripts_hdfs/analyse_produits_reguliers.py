from pyspark.sql import SparkSession
from pyspark.sql.functions import col

spark = SparkSession.builder \
    .appName("AntiGaspillage-ProduitsReguliers") \
    .master("local[*]") \
    .getOrCreate()

spark.sparkContext.setLogLevel("WARN")

df = spark.read \
    .option("header", True) \
    .option("inferSchema", True) \
    .csv("hdfs://localhost:9000/anti-gaspillage/output/analyse_regularite")

# Garder les produits avec une moyenne d'au moins 1 unité vendue par jour
produits = df.filter(
    (col("moyenne_quotidienne") >= 1) & (col("jours_observes") >= 30)
)

# Trier du plus régulier au moins régulier
produits = produits.orderBy(
    col("coefficient_variation").asc()
)

print("\n===== PRODUITS AVEC DES VENTES REGULIERES =====")

produits.select(
    "article",
    "moyenne_quotidienne",
    "ecart_type",
    "jours_observes",
    "jours_sans_vente",
    "coefficient_variation"
).show(20, truncate=False)

spark.stop()
