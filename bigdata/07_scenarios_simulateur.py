"""
07_scenarios_simulateur.py — Scénarios du simulateur anti-gaspillage (pour Kibana).

Kibana ne permet pas de saisir un chiffre : on calcule donc à l'avance, avec Spark,
toutes les situations possibles pour chaque produit prévu (49 produits) :
  - chaque quantité de stock restant, unité par unité, de 0 à 2 x la demande prévue
  - 3 délais de péremption : aujourd'hui, demain, dans 2 jours ou plus
Dans Kibana, on tape la quantité de stock et on lit le résultat correspondant.

Règles (identiques au script 04 et au simulateur Streamlit) :
  quantite_cible      = arrondi supérieur (prévision + 0,5 x MAE du produit)
  quantite_a_preparer = max(0, quantite_cible - stock_restant)
  surplus             = stock_restant - prévision
  réduction           = 50 % si surplus > 50 % de la prévision et péremption <= 1 jour
                        30 % si surplus > 0 et péremption <= 1 jour
                        0 %  sinon

Résultat : resultats/scenarios_simulateur.csv (chargé par Logstash -> index ag-simulateur)

Lancement (Ubuntu/WSL, racine du projet, venv activé) :
    python bigdata/07_scenarios_simulateur.py
"""

import os

from pyspark.sql import functions as F

from commun import creer_spark, PREVISIONS, RESULTATS, ecrire_csv_unique

spark = creer_spark("AntiGaspillage-07-Scenarios")

reco = spark.read.parquet(os.path.join(PREVISIONS, "recommandations")).select(
    "date", "article", "prevision", "MAE", "marge_securite", "quantite_cible")

peremptions = spark.createDataFrame(
    [("1 - périme aujourd'hui", 0), ("2 - périme demain", 1), ("3 - périme dans 2 jours ou plus", 2)],
    ["peremption", "jours_avant_peremption"])

sc = (
    reco.withColumn("stock_restant", F.explode(F.sequence(F.lit(0), F.ceil(2 * F.col("prevision")).cast("int"))))
    .crossJoin(peremptions)
    .withColumn("pourcentage_stock", F.round(100 * F.col("stock_restant") / F.col("prevision")).cast("int"))
    .withColumn("quantite_a_preparer",
                F.greatest(F.col("quantite_cible") - F.col("stock_restant"), F.lit(0)).cast("int"))
    .withColumn("surplus", F.round(F.col("stock_restant") - F.col("prevision"), 1))
    .withColumn("reduction_proposee",
                F.when((F.col("surplus") > 0) & (F.col("jours_avant_peremption") <= 1)
                       & (F.col("surplus") > 0.5 * F.col("prevision")), 50)
                 .when((F.col("surplus") > 0) & (F.col("jours_avant_peremption") <= 1), 30)
                 .otherwise(0))
    .withColumn(
        "conseil",
        F.when(F.col("reduction_proposee") > 0,
               F.format_string("Risque d'invendus : environ %.0f unités de trop. Ne pas produire et proposer -%d %% sur le stock restant.",
                               F.col("surplus"), F.col("reduction_proposee")))
         .when(F.col("surplus") > 0,
               F.lit("Stock suffisant et encore frais : ne rien produire aujourd'hui, pas de réduction nécessaire."))
         .otherwise(F.format_string("Pas de surplus prévu : préparer %d unités.", F.col("quantite_a_preparer"))))
    .select("date", "article", "prevision", "MAE", "marge_securite", "quantite_cible",
            "pourcentage_stock", "stock_restant", "peremption", "jours_avant_peremption",
            "quantite_a_preparer", "surplus", "reduction_proposee", "conseil")
    .orderBy("article", "stock_restant", "peremption")
)

print("\n===== SCENARIOS DU SIMULATEUR =====")
print("Nombre de scénarios :", sc.count())
print("\nExemple : TRADITIONAL BAGUETTE")
sc.filter((F.col("article") == "TRADITIONAL BAGUETTE")
          & F.col("stock_restant").isin(0, 100, 195, 230, 250, 300)).select(
    "stock_restant", "pourcentage_stock", "peremption", "quantite_a_preparer", "reduction_proposee"
).show(18, truncate=False)

sc.write.mode("overwrite").parquet(os.path.join(PREVISIONS, "scenarios_simulateur"))
ecrire_csv_unique(sc, os.path.join(RESULTATS, "scenarios_simulateur.csv"))
print("Scénarios enregistrés :", os.path.join(RESULTATS, "scenarios_simulateur.csv"))

spark.stop()
