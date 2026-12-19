
from pyspark.sql import SparkSession
from pyspark.sql.functions import col, sum, to_date, regexp_replace

spark = SparkSession.builder \
    .appName("AntiGaspillage-VentesParProduitDate") \
    .master("local[*]") \
    .getOrCreate()

spark.sparkContext.setLogLevel("WARN")

# 1. Lecture depuis HDFS
df = spark.read \
    .option("header", True) \
    .option("inferSchema", True) \
    .csv("hdfs://localhost:9000/anti-gaspillage/input/bakery_sales.csv")

# 2. Nettoyage
df = df.drop("_c0")

df = df.withColumn("Quantity", col("Quantity").cast("double"))

df = df.withColumn(
    "date",
    to_date(col("date"), "yyyy-MM-dd")
)

df = df.filter(
    col("date").isNotNull() &
    col("article").isNotNull() &
    col("Quantity").isNotNull() &
    (col("Quantity") > 0)
)

# 3. Regroupement par date et produit
ventes_date = df.groupBy("date", "article").agg(
    sum("Quantity").alias("quantite_vendue")
)

# 4. Affichage
print("===== VENTES PAR PRODUIT ET PAR DATE =====")

ventes_date.orderBy("date", "article").show(20, truncate=False)

print("Nombre de lignes résultat :", ventes_date.count())

# 5. Enregistrement dans HDFS
ventes_date.write \
    .mode("overwrite") \
    .option("header", True) \
    .csv("hdfs://localhost:9000/anti-gaspillage/output/ventes_par_produit_date")

print("Résultats enregistrés dans HDFS.")

spark.stop()
