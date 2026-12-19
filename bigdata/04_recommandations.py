"""
04_recommandations.py — Prévision du lendemain + quantité à préparer + réduction.

Ce que fait ce script :
  1. recharge le modèle MLlib entraîné par le script 03 ;
  2. prévoit la demande du jour suivant la dernière date connue (J+1) pour chaque produit ;
  3. lit le stock encore utilisable (fichier donnees/stock_utilisable.csv) ;
  4. calcule :
       marge_securite      = 0,5 x MAE du produit (erreur moyenne mesurée au script 03)
       quantite_cible      = arrondi supérieur (prévision + marge_securite)
       quantite_a_preparer = max(0, quantite_cible - stock_utilisable)
       surplus             = stock_utilisable - prévision   (si positif = risque d'invendus)
       reduction_proposee  = 0 % si pas de surplus
                             30 % si surplus et péremption dans <= 1 jour
                             50 % si surplus > 50 % de la prévision et péremption <= 1 jour
  5. enregistre les recommandations (Parquet + CSV).

Le fichier donnees/stock_utilisable.csv est créé automatiquement (stock = 0) s'il
n'existe pas. On peut y saisir le stock réel non périmé (plus tard : export depuis Odoo).

Lancement (Ubuntu/WSL, racine du projet, venv activé) :
    python bigdata/04_recommandations.py
"""

import os

import pandas as pd
from pyspark.ml import PipelineModel
from pyspark.sql import functions as F

from commun import (creer_spark, ANALYSES, PREVISIONS, RESULTATS, MODELES, DONNEES,
                    ajouter_features, ecrire_csv_unique)

FACTEUR_MARGE = 0.5          # 0 = aucune marge (risque de rupture) ; 1 = marge large (risque de gaspillage)

spark = creer_spark("AntiGaspillage-04-Recommandations")

modele = PipelineModel.load(os.path.join(MODELES, "modele_prevision"))
erreurs = spark.read.parquet(os.path.join(PREVISIONS, "erreurs_par_produit")).select("article", "MAE")
produits = erreurs.select("article")

# ---------------------------------------------------------------------------
# 1. Historique complet (jours d'ouverture) + ligne vide pour J+1
# ---------------------------------------------------------------------------
ventes_jour = spark.read.parquet(os.path.join(ANALYSES, "ventes_par_produit_date"))
derniere_date = ventes_jour.agg(F.max("date")).first()[0]
date_prevue = spark.sql(f"SELECT date_add(DATE'{derniere_date}', 1) AS d").first()["d"]
print(f"\nDernière date connue : {derniere_date} -> prévision pour le {date_prevue}")

jours_ouverts = ventes_jour.select("date").distinct()
historique = (produits.crossJoin(jours_ouverts)
              .join(ventes_jour, ["article", "date"], "left")
              .withColumn("quantite_vendue", F.coalesce("quantite_vendue", F.lit(0.0))))
ligne_future = produits.withColumn("date", F.lit(date_prevue)) \
                       .withColumn("quantite_vendue", F.lit(None).cast("double"))

a_prevoir = (ajouter_features(historique.unionByName(ligne_future))
             .filter(F.col("date") == F.lit(date_prevue))
             .withColumn("moyenne_meme_jour_4", F.coalesce("moyenne_meme_jour_4", "moyenne_7")))

previsions = (modele.transform(a_prevoir)
              .select("article", "date",
                      F.round(F.greatest(F.col("prediction"), F.lit(0.0)), 1).alias("prevision")))

# ---------------------------------------------------------------------------
# 2. Stock utilisable
# ---------------------------------------------------------------------------
fichier_stock = os.path.join(DONNEES, "stock_utilisable.csv")
if not os.path.exists(fichier_stock):
    liste = [r["article"] for r in produits.orderBy("article").collect()]
    pd.DataFrame({"article": liste, "stock_utilisable": 0, "jours_avant_peremption": 1}) \
      .to_csv(fichier_stock, index=False, encoding="utf-8")
    print("Fichier de stock créé (stock = 0 partout) :", fichier_stock)

stock = (spark.read.option("header", True).csv(fichier_stock)
         .select("article",
                 F.col("stock_utilisable").cast("double"),
                 F.col("jours_avant_peremption").cast("int")))

# ---------------------------------------------------------------------------
# 3. Règles de recommandation
# ---------------------------------------------------------------------------
reco = (
    previsions.join(erreurs, "article", "left")
    .join(stock, "article", "left")
    .fillna({"stock_utilisable": 0.0, "jours_avant_peremption": 1, "MAE": 0.0})
    .withColumn("marge_securite", F.round(F.col("MAE") * FACTEUR_MARGE, 1))
    .withColumn("quantite_cible", F.ceil(F.col("prevision") + F.col("marge_securite")))
    .withColumn("quantite_a_preparer",
                F.greatest(F.col("quantite_cible") - F.col("stock_utilisable"), F.lit(0.0)).cast("int"))
    .withColumn("surplus", F.round(F.col("stock_utilisable") - F.col("prevision"), 1))
    .withColumn(
        "reduction_proposee",
        F.when((F.col("surplus") > 0) & (F.col("jours_avant_peremption") <= 1)
               & (F.col("surplus") > 0.5 * F.col("prevision")), 50)
         .when((F.col("surplus") > 0) & (F.col("jours_avant_peremption") <= 1), 30)
         .otherwise(0))
    .select("date", "article", "prevision", "MAE", "marge_securite", "quantite_cible",
            "stock_utilisable", "jours_avant_peremption", "quantite_a_preparer",
            "surplus", "reduction_proposee")
    .orderBy(F.col("prevision").desc())
)

print("\n===== RECOMMANDATIONS POUR LE", date_prevue, "=====")
reco.show(20, truncate=False)

reco.write.mode("overwrite").parquet(os.path.join(PREVISIONS, "recommandations"))
ecrire_csv_unique(reco, os.path.join(RESULTATS, "recommandations.csv"))
print("Recommandations enregistrées :", os.path.join(RESULTATS, "recommandations.csv"))

spark.stop()
