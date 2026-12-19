"""
02_analyses_spark.py — Analyses descriptives avec Spark SQL (sans HDFS).

Reprend les analyses déjà faites (mêmes règles de calcul) mais en lisant le
data lake Parquet local au lieu de HDFS :
  A. ventes par produit (quantité, chiffre d'affaires, prix moyen)
  B. ventes par produit et par date
  C. produits les moins vendus
  D. régularité des ventes (moyenne, écart-type, min, max, jours sans vente, CV)
  E. produits réguliers (moyenne >= 1 et >= 30 jours observés, triés par CV)
  F. ventes par jour de la semaine (utile pour savoir quand préparer plus/moins)

Chaque résultat est enregistré :
  - en Parquet dans lake/analyses/<nom>   (pour les scripts suivants)
  - en CSV dans resultats/<nom>.csv       (pour Excel / le rapport)

Lancement (Ubuntu/WSL, racine du projet, venv activé) :
    python bigdata/02_analyses_spark.py
"""

import os

from pyspark.sql import functions as F

from commun import creer_spark, VENTES_NETTOYEES, ANALYSES, RESULTATS, ecrire_csv_unique

spark = creer_spark("AntiGaspillage-02-Analyses")

ventes = spark.read.parquet(VENTES_NETTOYEES)
ventes.createOrReplaceTempView("ventes")     # permet aussi d'écrire du Spark SQL


def sauvegarder(df, nom):
    df.write.mode("overwrite").parquet(os.path.join(ANALYSES, nom))
    ecrire_csv_unique(df, os.path.join(RESULTATS, nom + ".csv"))


# A. Ventes par produit (écrit en Spark SQL pour montrer les deux syntaxes)
ventes_par_produit = spark.sql("""
    SELECT article,
           SUM(Quantity)                   AS quantite_totale,
           ROUND(SUM(chiffre_affaires), 2) AS chiffre_affaires,
           ROUND(AVG(unit_price), 2)       AS prix_moyen
    FROM ventes
    GROUP BY article
    ORDER BY quantite_totale DESC
""")
print("\n===== A. TOP 10 DES PRODUITS LES PLUS VENDUS =====")
ventes_par_produit.show(10, truncate=False)
sauvegarder(ventes_par_produit, "ventes_par_produit")

# B. Ventes par produit et par date
ventes_produit_date = (
    ventes.groupBy("date", "article")
    .agg(F.sum("Quantity").alias("quantite_vendue"))
    .orderBy("date", "article")
)
print("===== B. VENTES PAR PRODUIT ET PAR DATE =====")
print("Nombre de lignes :", ventes_produit_date.count())
sauvegarder(ventes_produit_date, "ventes_par_produit_date")

# C. Produits les moins vendus
moins_vendus = ventes_par_produit.orderBy(F.col("quantite_totale").asc())
print("\n===== C. 10 PRODUITS LES MOINS VENDUS =====")
moins_vendus.show(10, truncate=False)
sauvegarder(moins_vendus, "produits_moins_vendus")

# D. Régularité : on complète chaque produit avec les jours sans vente (= 0)
#    entre sa première et sa dernière vente (même méthode que l'analyse initiale)
bornes = ventes_produit_date.groupBy("article").agg(
    F.min("date").alias("premiere_vente"), F.max("date").alias("derniere_vente")
)
calendrier = bornes.select(
    "article", F.explode(F.sequence("premiere_vente", "derniere_vente")).alias("date")
)
serie_complete = (
    calendrier.join(ventes_produit_date, ["article", "date"], "left")
    .withColumn("quantite_vendue", F.coalesce("quantite_vendue", F.lit(0.0)))
)
regularite = (
    serie_complete.groupBy("article").agg(
        F.round(F.avg("quantite_vendue"), 2).alias("moyenne_quotidienne"),
        F.round(F.stddev_pop("quantite_vendue"), 2).alias("ecart_type"),
        F.min("quantite_vendue").alias("quantite_min"),
        F.max("quantite_vendue").alias("quantite_max"),
        F.count("*").alias("jours_observes"),
        F.sum(F.when(F.col("quantite_vendue") == 0, 1).otherwise(0)).alias("jours_sans_vente"),
    )
    .withColumn(
        "coefficient_variation",
        F.when(F.col("moyenne_quotidienne") > 0,
               F.round(F.col("ecart_type") / F.col("moyenne_quotidienne"), 2)),
    )
)
sauvegarder(regularite, "analyse_regularite")

# E. Produits réguliers
produits_reguliers = (
    regularite.filter((F.col("moyenne_quotidienne") >= 1) & (F.col("jours_observes") >= 30))
    .orderBy(F.col("coefficient_variation").asc())
)
print("===== E. PRODUITS AUX VENTES LES PLUS REGULIERES (CV croissant) =====")
produits_reguliers.select(
    "article", "moyenne_quotidienne", "ecart_type", "jours_observes",
    "jours_sans_vente", "coefficient_variation"
).show(10, truncate=False)
print("Nombre de produits réguliers :", produits_reguliers.count())
sauvegarder(produits_reguliers, "produits_reguliers")

# F. Ventes moyennes par jour de la semaine (tous produits)
par_jour_semaine = (
    ventes.groupBy("date", "jour_semaine").agg(F.sum("Quantity").alias("q"))
    .groupBy("jour_semaine")
    .agg(F.round(F.avg("q"), 1).alias("quantite_moyenne_par_jour"),
         F.count("*").alias("nb_jours_ouverts"))
    .orderBy(F.col("quantite_moyenne_par_jour").desc())
)
print("===== F. VENTES MOYENNES PAR JOUR DE LA SEMAINE =====")
par_jour_semaine.show(truncate=False)
sauvegarder(par_jour_semaine, "ventes_par_jour_semaine")

print("Résultats Parquet :", ANALYSES)
print("Résultats CSV     :", RESULTATS)

spark.stop()
