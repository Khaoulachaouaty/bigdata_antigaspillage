
from pyspark.sql import SparkSession

# Création de la session Spark
spark = (
    SparkSession.builder
    .appName("ProjetAntiGaspillage")
    .master("local[*]")
    .getOrCreate()
)

print("Spark fonctionne correctement !")
print("Version Spark :", spark.version)

# Création d'un petit DataFrame de test
data = [
    ("BAGUETTE", 100),
    ("CROISSANT", 50),
    ("PAIN AU CHOCOLAT", 40)
]

df = spark.createDataFrame(
    data,
    ["produit", "quantite"]
)

df.show()

spark.stop()
