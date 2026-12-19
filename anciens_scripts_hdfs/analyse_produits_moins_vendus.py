
from pyspark.sql import SparkSession
from pyspark.sql.functions import col, sum, count, avg, round

# 1. Création de la session Spark
spark = SparkSession.builder \
    .appName("AntiGaspillage-ProduitsMoinsVendus") \
    .master("local[*]") \
    .getOrCreate()

spark.sparkContext.setLogLevel("WARN")

# 2. Lecture des données depuis HDFS
df = spark.read \
    .option("header", True) \
    .option("inferSchema", True) \
    .csv("hdfs://localhost:9000/anti-gaspillage/input/bakery_sales.csv")

# 3. Nettoyage des données
df = df.drop("_c0")

df = df.withColumn(
    "Quantity",
    col("Quantity").cast("double")
)

df = df.filter(
    col("article").isNotNull() &
    col("Quantity").isNotNull() &
    (col("Quantity") > 0)
)

# 4. Analyse des ventes par produit
analyse = df.groupBy("article").agg(
    round(sum("Quantity"), 2).alias("quantite_totale"),
    count("*").alias("nombre_transactions"),
    round(avg("Quantity"), 2).alias("quantite_moyenne_transaction")
)

# 5. Classement des produits les moins vendus
moins_vendus = analyse.orderBy(
    col("quantite_totale").asc()
)

print("\n===== LES 20 PRODUITS LES MOINS VENDUS =====")

moins_vendus.show(20, truncate=False)

# 6. Enregistrement dans HDFS
moins_vendus.write \
    .mode("overwrite") \
    .option("header", True) \
    .csv("hdfs://localhost:9000/anti-gaspillage/output/produits_moins_vendus")

print("\nRésultats enregistrés dans HDFS.")

spark.stop()
