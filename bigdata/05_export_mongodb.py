"""
05_export_mongodb.py — Stockage des résultats Big Data dans MongoDB (NoSQL).

Pourquoi : Spark calcule, MongoDB SERT les résultats. Odoo et le tableau de bord
lisent MongoDB sans relancer Spark. Chaque ligne devient un document JSON.

Base : anti_gaspillage   (serveur : mongodb://localhost:27018)
Collections créées :
  - recommandations        : prévision J+1, quantité à préparer, réduction (par produit)
  - previsions             : prévisions vs ventes réelles sur la période de test
  - performances_modeles   : MAE / RMSE de chaque modèle
  - erreurs_par_produit    : MAE / RMSE par produit
  - produits_reguliers     : indicateurs de régularité
  - ventes_journalieres    : quantité vendue par produit et par jour (historique)

Lancement (Ubuntu/WSL, racine du projet, venv activé, MongoDB démarré) :
    python bigdata/05_export_mongodb.py
"""

import os
from datetime import datetime, timezone

import pandas as pd
from pymongo import MongoClient, ASCENDING

from commun import creer_spark, ANALYSES, PREVISIONS, RESULTATS

URI = os.environ.get("MONGO_URI", "mongodb://localhost:27018")

spark = creer_spark("AntiGaspillage-05-MongoDB")


def lire(chemin):
    """Lit un résultat Parquet avec Spark et le convertit en liste de documents."""
    pdf = spark.read.parquet(chemin).toPandas()
    if "date" in pdf.columns:
        pdf["date"] = pd.to_datetime(pdf["date"])          # date -> type Date MongoDB
    return [nettoyer(d) for d in pdf.to_dict("records")]


def nettoyer(doc):
    """Convertit les types numpy/pandas en types Python acceptés par MongoDB."""
    propre = {}
    for cle, val in doc.items():
        if isinstance(val, pd.Timestamp):
            val = val.to_pydatetime()
        elif hasattr(val, "item"):          # numpy.int64, numpy.float64...
            val = val.item()
        if isinstance(val, float) and val != val:   # NaN -> null
            val = None
        propre[cle] = val
    return propre


sources = {
    "recommandations": os.path.join(PREVISIONS, "recommandations"),
    "previsions": os.path.join(PREVISIONS, "previsions_test"),
    "erreurs_par_produit": os.path.join(PREVISIONS, "erreurs_par_produit"),
    "produits_reguliers": os.path.join(ANALYSES, "produits_reguliers"),
    "ventes_journalieres": os.path.join(ANALYSES, "ventes_par_produit_date"),
}

client = MongoClient(URI, serverSelectionTimeoutMS=5000)
client.admin.command("ping")
print("\nConnexion MongoDB OK :", URI)
db = client["anti_gaspillage"]
horodatage = datetime.now(timezone.utc)

print("\n===== EXPORT VERS MONGODB =====")
for nom, chemin in sources.items():
    docs = lire(chemin)
    for d in docs:
        d["genere_le"] = horodatage
    db[nom].delete_many({})                 # on remplace l'ancienne version
    if docs:
        db[nom].insert_many(docs)
    print(f"  {nom:<22} {len(docs):>6} documents")

# Performances des modèles (petit CSV produit par le script 03)
metriques = pd.read_csv(os.path.join(RESULTATS, "metriques_modeles.csv"))
db["performances_modeles"].delete_many({})
db["performances_modeles"].insert_many(
    [{**nettoyer(r), "genere_le": horodatage} for r in metriques.to_dict("records")])
print(f"  {'performances_modeles':<22} {len(metriques):>6} documents")

# Index : accélèrent les recherches par produit et par date
db["recommandations"].create_index([("article", ASCENDING)])
db["previsions"].create_index([("article", ASCENDING), ("date", ASCENDING)])
db["ventes_journalieres"].create_index([("article", ASCENDING), ("date", ASCENDING)])

# Requêtes de vérification
print("\n===== VERIFICATION : recommandation pour TRADITIONAL BAGUETTE =====")
doc = db["recommandations"].find_one({"article": "TRADITIONAL BAGUETTE"}, {"_id": 0, "genere_le": 0})
print(doc)

print("\n===== VERIFICATION : agrégation MongoDB — ventes totales 2022 (top 5) =====")
pipeline = [
    {"$match": {"date": {"$gte": datetime(2022, 1, 1)}}},
    {"$group": {"_id": "$article", "total": {"$sum": "$quantite_vendue"}}},
    {"$sort": {"total": -1}},
    {"$limit": 5},
]
for r in db["ventes_journalieres"].aggregate(pipeline):
    print(f"  {r['_id']:<22} {r['total']:>10.0f}")

client.close()
spark.stop()
print("\nExport terminé.")
