"""
commun.py — Fonctions partagées par tous les scripts Big Data du projet.

Rôle :
  - définir les chemins (data lake local en Parquet, résultats, modèles) ;
  - créer la session Spark en mode local (sans Hadoop / HDFS) ;
  - construire les variables (features) utilisées par le modèle de prévision.

Tous les scripts se lancent depuis la RACINE du projet, par exemple :
    python bigdata/01_ingestion_parquet.py
"""

import os
import sys

from pyspark.sql import SparkSession, Window
from pyspark.sql import functions as F

# ---------------------------------------------------------------------------
# 1. Chemins du projet (tout est relatif à la racine du projet)
# ---------------------------------------------------------------------------
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CSV_BRUT = os.path.join(RACINE, "data", "Bakery_sales.csv")

LAKE = os.path.join(RACINE, "lake")                      # data lake local (Parquet)
VENTES_NETTOYEES = os.path.join(LAKE, "ventes_nettoyees")
ANALYSES = os.path.join(LAKE, "analyses")
PREVISIONS = os.path.join(LAKE, "previsions")

RESULTATS = os.path.join(RACINE, "resultats")            # CSV lisibles + graphiques
GRAPHIQUES = os.path.join(RESULTATS, "graphiques")
MODELES = os.path.join(RACINE, "modeles")                # modèle MLlib sauvegardé
DONNEES = os.path.join(RACINE, "donnees")                # entrées manuelles (stock)

for dossier in (LAKE, ANALYSES, PREVISIONS, RESULTATS, GRAPHIQUES, MODELES, DONNEES):
    os.makedirs(dossier, exist_ok=True)

# Date à partir de laquelle les données servent de TEST (3 derniers mois)
DATE_DEBUT_TEST = "2022-07-01"


# ---------------------------------------------------------------------------
# 2. Session Spark locale
# ---------------------------------------------------------------------------
def creer_spark(nom_application):
    """Crée une session Spark en mode local : Spark utilise tous les cœurs
    du processeur (local[*]) et lit/écrit directement sur le disque local."""
    os.environ["PYSPARK_PYTHON"] = sys.executable
    os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable

    spark = (
        SparkSession.builder
        .appName(nom_application)
        .master("local[*]")
        .config("spark.sql.shuffle.partitions", "8")      # petit volume -> peu de partitions
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.driver.memory", "2g")
        .config("spark.ui.showConsoleProgress", "false")  # pas de barres de progression
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def ecrire_csv_unique(df_spark, chemin_csv):
    """Écrit un petit résultat Spark dans UN seul fichier CSV lisible (Excel)."""
    df_spark.toPandas().to_csv(chemin_csv, index=False, encoding="utf-8")


def taille_dossier(chemin):
    """Taille totale d'un fichier ou d'un dossier, en octets."""
    if os.path.isfile(chemin):
        return os.path.getsize(chemin)
    total = 0
    for racine, _, fichiers in os.walk(chemin):
        for f in fichiers:
            total += os.path.getsize(os.path.join(racine, f))
    return total


# ---------------------------------------------------------------------------
# 3. Construction des variables (features) pour la prévision
# ---------------------------------------------------------------------------
COLONNES_FEATURES = [
    "article_index",      # produit (encodé en nombre)
    "jour_semaine",       # 1 = dimanche ... 7 = samedi
    "mois",
    "jour_mois",
    "week_end",
    "lag_1",              # ventes du jour d'ouverture précédent
    "lag_7",              # ventes 7 jours d'ouverture avant
    "moyenne_7",          # moyenne des 7 jours d'ouverture précédents
    "moyenne_28",         # moyenne des 28 jours d'ouverture précédents
    "moyenne_meme_jour_4" # moyenne des 4 derniers mêmes jours de semaine
]


def ajouter_features(serie):
    """Ajoute les variables explicatives à une série quotidienne
    (colonnes attendues : article, date, quantite_vendue).

    Toutes les variables n'utilisent QUE le passé (jours précédents) :
    le modèle ne « triche » donc pas en regardant la valeur qu'il doit prévoir.
    """
    w = Window.partitionBy("article").orderBy("date")
    w_meme_jour = Window.partitionBy("article", "jour_semaine").orderBy("date")

    serie = (
        serie
        .withColumn("jour_semaine", F.dayofweek("date"))
        .withColumn("mois", F.month("date"))
        .withColumn("jour_mois", F.dayofmonth("date"))
        .withColumn("week_end", F.when(F.dayofweek("date").isin(1, 7), 1).otherwise(0))
        .withColumn("lag_1", F.lag("quantite_vendue", 1).over(w))
        .withColumn("lag_7", F.lag("quantite_vendue", 7).over(w))
        .withColumn("moyenne_7", F.avg("quantite_vendue").over(w.rowsBetween(-7, -1)))
        .withColumn("moyenne_28", F.avg("quantite_vendue").over(w.rowsBetween(-28, -1)))
        .withColumn("moyenne_meme_jour_4",
                    F.avg("quantite_vendue").over(w_meme_jour.rowsBetween(-4, -1)))
        .withColumn("nb_historique", F.count("quantite_vendue").over(w.rowsBetween(-28, -1)))
    )
    return serie
