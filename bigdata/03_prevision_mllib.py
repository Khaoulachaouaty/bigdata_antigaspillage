"""
03_prevision_mllib.py — Prévision des ventes quotidiennes par produit (Spark MLlib).

Étapes :
  1. Série quotidienne par produit sur les JOURS D'OUVERTURE de la boulangerie
     (un jour sans vente d'un produit alors que la boutique était ouverte = 0).
  2. Variables explicatives calculées uniquement avec le passé
     (jour de la semaine, mois, ventes de la veille, moyennes mobiles...).
  3. Découpage chronologique : entraînement avant le 2022-07-01, test après
     (on ne mélange jamais le futur dans l'entraînement).
  4. Comparaison de 3 approches sur la période de test :
       - Référence naïve : moyenne des 4 derniers mêmes jours de semaine
       - Random Forest (MLlib)
       - Gradient-Boosted Trees (MLlib)
     Métriques : MAE (erreur moyenne en unités) et RMSE (pénalise les grosses erreurs).
  5. Sauvegarde du meilleur modèle, des prévisions, des métriques et de graphiques.

Lancement (Ubuntu/WSL, racine du projet, venv activé) :
    python bigdata/03_prevision_mllib.py
"""

import os

import matplotlib
matplotlib.use("Agg")                        # génère des images sans écran
import matplotlib.pyplot as plt

from pyspark.ml import Pipeline
from pyspark.ml.evaluation import RegressionEvaluator
from pyspark.ml.feature import StringIndexer, VectorAssembler
from pyspark.ml.regression import GBTRegressor, RandomForestRegressor
from pyspark.sql import functions as F

from commun import (creer_spark, ANALYSES, PREVISIONS, RESULTATS, GRAPHIQUES, MODELES,
                    DATE_DEBUT_TEST, COLONNES_FEATURES, ajouter_features, ecrire_csv_unique)

spark = creer_spark("AntiGaspillage-03-Prevision")

# ---------------------------------------------------------------------------
# 1. Choix des produits et construction des séries quotidiennes
# ---------------------------------------------------------------------------
ventes_jour = spark.read.parquet(os.path.join(ANALYSES, "ventes_par_produit_date"))
reguliers = spark.read.parquet(os.path.join(ANALYSES, "produits_reguliers"))

# Produits réguliers (analyse 02) vendus sur au moins un an : assez d'historique
produits = reguliers.filter(F.col("jours_observes") >= 365).select("article")
print("\n===== 1. PRODUITS RETENUS POUR LA PREVISION =====")
print("Nombre de produits :", produits.count())

jours_ouverts = ventes_jour.select("date").distinct()
bornes = (ventes_jour.join(produits, "article")
          .groupBy("article").agg(F.min("date").alias("debut"), F.max("date").alias("fin")))
calendrier = (bornes.crossJoin(jours_ouverts)
              .filter((F.col("date") >= F.col("debut")) & (F.col("date") <= F.col("fin")))
              .select("article", "date"))
serie = (calendrier.join(ventes_jour, ["article", "date"], "left")
         .withColumn("quantite_vendue", F.coalesce("quantite_vendue", F.lit(0.0))))

# ---------------------------------------------------------------------------
# 2. Variables explicatives
# ---------------------------------------------------------------------------
donnees = (ajouter_features(serie)
           .filter(F.col("nb_historique") >= 28)          # au moins 28 jours de passé
           .withColumn("moyenne_meme_jour_4",
                       F.coalesce("moyenne_meme_jour_4", "moyenne_7"))
           .cache())

# ---------------------------------------------------------------------------
# 3. Découpage chronologique
# ---------------------------------------------------------------------------
train = donnees.filter(F.col("date") < DATE_DEBUT_TEST)
test = donnees.filter(F.col("date") >= DATE_DEBUT_TEST)
print("\n===== 2. DECOUPAGE =====")
print(f"Entraînement : {train.count()} lignes (avant {DATE_DEBUT_TEST})")
print(f"Test         : {test.count()} lignes (à partir du {DATE_DEBUT_TEST})")

# ---------------------------------------------------------------------------
# 4. Modèles
# ---------------------------------------------------------------------------
nb_produits = produits.count()
indexeur = StringIndexer(inputCol="article", outputCol="article_index", handleInvalid="keep")
assembleur = VectorAssembler(inputCols=COLONNES_FEATURES, outputCol="features")

modeles = {
    "Random Forest": RandomForestRegressor(
        labelCol="quantite_vendue", featuresCol="features", numTrees=100,
        maxDepth=8, maxBins=max(32, nb_produits + 2), seed=42),
    "Gradient-Boosted Trees": GBTRegressor(
        labelCol="quantite_vendue", featuresCol="features", maxIter=80,
        maxDepth=5, stepSize=0.1, maxBins=max(32, nb_produits + 2), seed=42),
}

mae = RegressionEvaluator(labelCol="quantite_vendue", predictionCol="prediction", metricName="mae")
rmse = RegressionEvaluator(labelCol="quantite_vendue", predictionCol="prediction", metricName="rmse")

resultats = []
# Référence naïve (pas d'apprentissage)
ref = test.withColumn("prediction", F.col("moyenne_meme_jour_4"))
resultats.append(("Référence naïve (moy. 4 mêmes jours)", mae.evaluate(ref), rmse.evaluate(ref)))

pipelines_entraines = {}
predictions_test = {}
for nom, algo in modeles.items():
    print(f"Entraînement : {nom} ...")
    pipeline = Pipeline(stages=[indexeur, assembleur, algo]).fit(train)
    pred = pipeline.transform(test).withColumn(
        "prediction", F.greatest(F.col("prediction"), F.lit(0.0)))   # pas de vente négative
    pipelines_entraines[nom] = pipeline
    predictions_test[nom] = pred
    resultats.append((nom, mae.evaluate(pred), rmse.evaluate(pred)))

metriques = spark.createDataFrame(resultats, ["modele", "MAE", "RMSE"]) \
    .withColumn("MAE", F.round("MAE", 2)).withColumn("RMSE", F.round("RMSE", 2))
print("\n===== 3. EVALUATION SUR LA PERIODE DE TEST =====")
metriques.show(truncate=False)
ecrire_csv_unique(metriques, os.path.join(RESULTATS, "metriques_modeles.csv"))

# Meilleur modèle = plus petit RMSE parmi les modèles MLlib
meilleur_nom = min((r for r in resultats if r[0] in modeles), key=lambda r: r[2])[0]
meilleur = pipelines_entraines[meilleur_nom]
pred = predictions_test[meilleur_nom]
print("Meilleur modèle :", meilleur_nom)

# Importance des variables (quelles informations le modèle utilise le plus)
importances = meilleur.stages[-1].featureImportances.toArray()
print("\n===== 4. IMPORTANCE DES VARIABLES =====")
for nom_var, imp in sorted(zip(COLONNES_FEATURES, importances), key=lambda x: -x[1]):
    print(f"  {nom_var:<22} {imp:.3f}")

# Sauvegarde du modèle (réutilisé par le script 04)
meilleur.write().overwrite().save(os.path.join(MODELES, "modele_prevision"))
with open(os.path.join(MODELES, "meilleur_modele.txt"), "w", encoding="utf-8") as f:
    f.write(meilleur_nom)

# ---------------------------------------------------------------------------
# 5. Erreurs par produit + sauvegarde des prévisions
# ---------------------------------------------------------------------------
pred = pred.withColumn("prevision_reference", F.col("moyenne_meme_jour_4"))
erreurs_produit = (
    pred.groupBy("article").agg(
        F.round(F.avg("quantite_vendue"), 2).alias("ventes_moyennes_test"),
        F.round(F.avg("prediction"), 2).alias("prevision_moyenne"),
        F.round(F.avg(F.abs(F.col("quantite_vendue") - F.col("prediction"))), 2).alias("MAE"),
        F.round(F.sqrt(F.avg(F.pow(F.col("quantite_vendue") - F.col("prediction"), 2))), 2).alias("RMSE"),
        F.round(F.avg(F.abs(F.col("quantite_vendue") - F.col("prevision_reference"))), 2).alias("MAE_reference"),
    )
    .orderBy(F.col("ventes_moyennes_test").desc())
)
print("\n===== 5. ERREUR PAR PRODUIT (meilleur modèle) =====")
erreurs_produit.show(15, truncate=False)
erreurs_produit.write.mode("overwrite").parquet(os.path.join(PREVISIONS, "erreurs_par_produit"))
ecrire_csv_unique(erreurs_produit, os.path.join(RESULTATS, "erreurs_par_produit.csv"))

sortie = pred.select("date", "article", "quantite_vendue",
                     F.round("prediction", 1).alias("prevision"),
                     F.round("prevision_reference", 1).alias("prevision_reference"))
sortie.write.mode("overwrite").parquet(os.path.join(PREVISIONS, "previsions_test"))
ecrire_csv_unique(sortie.orderBy("article", "date"), os.path.join(RESULTATS, "previsions_test.csv"))

# ---------------------------------------------------------------------------
# 6. Graphiques
# ---------------------------------------------------------------------------
pdf = sortie.toPandas()
top3 = erreurs_produit.limit(3).toPandas()["article"].tolist()
fig, axes = plt.subplots(len(top3), 1, figsize=(12, 3.6 * len(top3)), sharex=True)
for ax, article in zip(axes, top3):
    d = pdf[pdf["article"] == article].sort_values("date")
    ax.plot(d["date"], d["quantite_vendue"], label="Ventes réelles", color="#333333", lw=1.6)
    ax.plot(d["date"], d["prevision"], label=f"Prévision {meilleur_nom}", color="#1f77b4", lw=1.6)
    ax.plot(d["date"], d["prevision_reference"], label="Référence naïve",
            color="#ff7f0e", lw=1, ls="--")
    ax.set_title(article)
    ax.set_ylabel("Quantité / jour")
    ax.grid(alpha=0.3)
axes[0].legend(loc="upper left")
fig.suptitle("Ventes réelles et prévisions — période de test")
fig.tight_layout()
fig.savefig(os.path.join(GRAPHIQUES, "previsions_top3.png"), dpi=120)

m = metriques.toPandas()
fig, ax = plt.subplots(figsize=(9, 4))
x = range(len(m))
ax.bar([i - 0.2 for i in x], m["MAE"], width=0.4, label="MAE")
ax.bar([i + 0.2 for i in x], m["RMSE"], width=0.4, label="RMSE")
ax.set_xticks(list(x))
ax.set_xticklabels(m["modele"], fontsize=8)
ax.set_ylabel("Erreur (unités / jour)")
ax.set_title("Comparaison des modèles (plus bas = meilleur)")
ax.legend()
ax.grid(axis="y", alpha=0.3)
fig.tight_layout()
fig.savefig(os.path.join(GRAPHIQUES, "comparaison_modeles.png"), dpi=120)

print("\nGraphiques :", GRAPHIQUES)
print("Modèle sauvegardé :", os.path.join(MODELES, "modele_prevision"))

spark.stop()
