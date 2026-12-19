"""
08_boucle_odoo.py — Boucle ERP ↔ Big Data : prévisions à partir des données d'Odoo (2026).

Odoo (bouton « Envoyer au Big Data ») écrit dans MongoDB :
  - ventes_odoo : les lignes de vente confirmées (date, article, quantité)
  - stock_odoo  : le stock par lot avec sa date de péremption
Ce script :
  1. lit ces deux collections ;
  2. construit la série quotidienne des ventes Odoo par produit ;
  3. prévoit la demande du jour suivant la dernière vente avec le modèle GBT déjà entraîné (script 03) ;
  4. calcule la quantité à préparer et la réduction avec le STOCK RÉEL d'Odoo
     (lots non périmés ; péremption = celle du lot qui périme en premier) ;
  5. remplace la collection MongoDB « recommandations » (relue par Odoo avec « Importer depuis MongoDB »)
     et écrit resultats/recommandations_odoo.csv et resultats/ventes_odoo_par_jour.csv (pour Kibana).

Lancement (Ubuntu/WSL, racine du projet, venv activé, MongoDB démarré) :
    python bigdata/08_boucle_odoo.py
"""

import math
import os
from datetime import datetime, timezone

import pandas as pd
from pymongo import MongoClient
from pyspark.ml import PipelineModel
from pyspark.sql import functions as F

from commun import creer_spark, PREVISIONS, RESULTATS, MODELES, ajouter_features, ecrire_csv_unique

URI = os.environ.get("MONGO_URI", "mongodb://localhost:27018")
FACTEUR_MARGE = 0.5

client = MongoClient(URI, serverSelectionTimeoutMS=5000)
db = client["anti_gaspillage"]
ventes_docs = list(db["ventes_odoo"].find({}, {"_id": 0, "date": 1, "article": 1, "quantite": 1}))
stock_docs = list(db["stock_odoo"].find({}, {"_id": 0, "article": 1, "lot": 1, "quantite": 1,
                                              "jours_avant_peremption": 1}))
print("\n===== 1. DONNEES RECUES D'ODOO (MongoDB) =====")
print("Lignes de vente :", len(ventes_docs), "| lignes de stock :", len(stock_docs))
if not ventes_docs:
    raise SystemExit("Aucune vente Odoo dans MongoDB : clique d'abord « Envoyer au Big Data » dans Odoo.")

spark = creer_spark("AntiGaspillage-08-BoucleOdoo")

pdv = pd.DataFrame(ventes_docs)
pdv["date"] = pd.to_datetime(pdv["date"]).dt.date
pdv["quantite"] = pdv["quantite"].astype(float)
ventes = spark.createDataFrame(pdv[["date", "article", "quantite"]])

# 2. Série quotidienne (jours où la boutique a vendu = jours d'ouverture)
ventes_jour = ventes.groupBy("date", "article").agg(F.sum("quantite").alias("quantite_vendue"))
jours = ventes_jour.select("date").distinct()
produits = ventes_jour.select("article").distinct()
serie = (produits.crossJoin(jours).join(ventes_jour, ["article", "date"], "left")
         .withColumn("quantite_vendue", F.coalesce("quantite_vendue", F.lit(0.0))))
derniere = ventes_jour.agg(F.min("date"), F.max("date"), F.countDistinct("date")).first()
date_prevue = spark.sql(f"SELECT date_add(DATE'{derniere[1]}', 1) AS d").first()["d"]
print(f"Ventes Odoo du {derniere[0]} au {derniere[1]} ({derniere[2]} jours) -> prévision pour le {date_prevue}")

ecrire_csv_unique(ventes_jour.orderBy("date", "article"), os.path.join(RESULTATS, "ventes_odoo_par_jour.csv"))

# 3. Prévision avec le modèle GBT entraîné au script 03
ligne_future = produits.withColumn("date", F.lit(date_prevue)).withColumn("quantite_vendue", F.lit(None).cast("double"))
a_prevoir = (ajouter_features(serie.unionByName(ligne_future))
             .filter(F.col("date") == F.lit(date_prevue))
             .withColumn("moyenne_meme_jour_4", F.coalesce("moyenne_meme_jour_4", "moyenne_7")))
modele = PipelineModel.load(os.path.join(MODELES, "modele_prevision"))
prev = (modele.transform(a_prevoir)
        .select("article", F.round(F.greatest(F.col("prediction"), F.lit(0.0)), 1).alias("prevision"))
        .toPandas())

erreurs = spark.read.parquet(os.path.join(PREVISIONS, "erreurs_par_produit")).select("article", "MAE").toPandas()
mae_defaut = float(erreurs["MAE"].mean())
prev = prev.merge(erreurs, on="article", how="left").fillna({"MAE": mae_defaut})

# 4. Stock réel d'Odoo : lots encore utilisables (jours >= 0), péremption du premier lot
pds = pd.DataFrame(stock_docs) if stock_docs else pd.DataFrame(columns=["article", "lot", "quantite", "jours_avant_peremption"])
pds["jours"] = pd.to_numeric(pds.get("jours_avant_peremption"), errors="coerce").fillna(99)
utilisable = pds[pds["jours"] >= 0]
stock = (utilisable.groupby("article").agg(stock_utilisable=("quantite", "sum"),
                                           jours_avant_peremption=("jours", "min")).reset_index())
perime = pds[pds["jours"] < 0].groupby("article")["quantite"].sum().rename("stock_perime").reset_index()

reco = prev.merge(stock, on="article", how="left").merge(perime, on="article", how="left")
reco = reco.fillna({"stock_utilisable": 0.0, "jours_avant_peremption": 99, "stock_perime": 0.0})


def regle(r):
    marge = round(FACTEUR_MARGE * r.MAE, 1)
    cible = math.ceil(r.prevision + marge)
    a_preparer = max(0, int(cible - r.stock_utilisable))
    surplus = round(r.stock_utilisable - r.prevision, 1)
    if surplus > 0 and r.jours_avant_peremption <= 1:
        reduction = 50 if surplus > 0.5 * r.prevision else 30
    else:
        reduction = 0
    return pd.Series({"marge_securite": marge, "quantite_cible": cible, "quantite_a_preparer": a_preparer,
                      "surplus": surplus, "reduction_proposee": reduction})


reco = pd.concat([reco, reco.apply(regle, axis=1)], axis=1)
reco["date"] = pd.Timestamp(date_prevue)
reco["source"] = "odoo"
reco["jours_avant_peremption"] = reco["jours_avant_peremption"].astype(int)
reco = reco.sort_values("prevision", ascending=False)[
    ["date", "article", "prevision", "MAE", "marge_securite", "quantite_cible", "stock_utilisable",
     "jours_avant_peremption", "stock_perime", "quantite_a_preparer", "surplus", "reduction_proposee", "source"]]

print(f"\n===== 2. RECOMMANDATIONS POUR LE {date_prevue} (stock réel Odoo) =====")
print(reco.drop(columns=["date", "source"]).to_string(index=False))

# 5. Retour vers MongoDB (lu par Odoo) + CSV (pour Kibana)
docs = []
for d in reco.to_dict("records"):
    d = {k: (v.item() if hasattr(v, "item") else v) for k, v in d.items()}
    d["date"] = reco["date"].iloc[0].to_pydatetime()
    d["genere_le"] = datetime.now(timezone.utc)
    docs.append(d)
db["recommandations"].delete_many({})
db["recommandations"].insert_many(docs)
reco.assign(date=reco["date"].dt.date).to_csv(os.path.join(RESULTATS, "recommandations_odoo.csv"),
                                              index=False, encoding="utf-8")
print(f"\n{len(docs)} recommandations écrites dans MongoDB (collection recommandations).")
print("Dans Odoo : Prévisions Big Data -> « 2. Importer depuis MongoDB ».")

client.close()
spark.stop()
