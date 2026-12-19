"""
09_gaspillage_evite.py — Combien de gaspillage la prévision MLlib évite-t-elle ?

Simulation sur la période de test (3 derniers mois, 49 produits, jours d'ouverture) :
chaque jour et pour chaque produit, la boulangerie produit selon une méthode, puis vend
ce que les clients ont réellement acheté (ventes réelles du dataset).

  Méthode naïve : production = arrondi sup. (moyenne des 4 derniers mêmes jours + 0,5 x MAE naïve du produit)
  Méthode MLlib : production = arrondi sup. (prévision GBT + 0,5 x MAE GBT du produit)
  (même règle de marge pour les deux : la comparaison est équitable)

  invendus = max(0, production - ventes réelles)   -> gaspillage
  ruptures = max(0, ventes réelles - production)   -> ventes manquées
  valeurs en euros = quantités x prix moyen du produit (dataset)

Résultats : resultats/gaspillage_evite.csv (par méthode), resultats/gaspillage_par_produit.csv,
resultats/graphiques/gaspillage_evite.png, et la collection MongoDB « gaspillage_evite ».

Lancement (Ubuntu/WSL, racine du projet, venv activé) :
    python bigdata/09_gaspillage_evite.py
"""

import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pyspark.sql import functions as F

from commun import creer_spark, ANALYSES, PREVISIONS, RESULTATS, GRAPHIQUES, ecrire_csv_unique

spark = creer_spark("AntiGaspillage-09-GaspillageEvite")

prev = spark.read.parquet(os.path.join(PREVISIONS, "previsions_test"))          # date, article, réel, 2 prévisions
err = spark.read.parquet(os.path.join(PREVISIONS, "erreurs_par_produit")).select("article", "MAE", "MAE_reference")
prix = spark.read.parquet(os.path.join(ANALYSES, "ventes_par_produit")).select("article", "prix_moyen")

base = prev.join(err, "article").join(prix, "article")

methodes = []
for nom, col_prev, col_mae in [("Méthode naïve", "prevision_reference", "MAE_reference"),
                               ("Prévision MLlib (GBT)", "prevision", "MAE")]:
    methodes.append(
        base.withColumn("methode", F.lit(nom))
        .withColumn("production", F.ceil(F.col(col_prev) + 0.5 * F.col(col_mae)))
        .withColumn("invendus", F.greatest(F.col("production") - F.col("quantite_vendue"), F.lit(0.0)))
        .withColumn("ruptures", F.greatest(F.col("quantite_vendue") - F.col("production"), F.lit(0.0)))
        .withColumn("valeur_invendus", F.col("invendus") * F.col("prix_moyen"))
        .withColumn("valeur_ruptures", F.col("ruptures") * F.col("prix_moyen"))
        .select("methode", "date", "article", "quantite_vendue", "production", "invendus", "ruptures",
                "valeur_invendus", "valeur_ruptures"))
sim = methodes[0].unionByName(methodes[1]).cache()

periode = sim.agg(F.min("date"), F.max("date"), F.countDistinct("date"), F.countDistinct("article")).first()
print(f"\n===== SIMULATION du {periode[0]} au {periode[1]} : {periode[2]} jours, {periode[3]} produits =====")

bilan = (sim.groupBy("methode").agg(
            F.sum("quantite_vendue").alias("ventes_reelles"),
            F.sum("production").alias("production"),
            F.sum("invendus").alias("invendus"),
            F.sum("ruptures").alias("ruptures"),
            F.round(F.sum("valeur_invendus"), 0).alias("valeur_invendus_eur"),
            F.round(F.sum("valeur_ruptures"), 0).alias("valeur_ruptures_eur"))
         .withColumn("taux_invendus_pct", F.round(100 * F.col("invendus") / F.col("production"), 1))
         .orderBy(F.col("invendus").desc()))
bilan.show(truncate=False)
b = {r["methode"]: r for r in bilan.collect()}
naif, ml = b["Méthode naïve"], b["Prévision MLlib (GBT)"]
evite = naif["invendus"] - ml["invendus"]
evite_eur = naif["valeur_invendus_eur"] - ml["valeur_invendus_eur"]
jours = periode[2]
print(f"Invendus évités : {evite:.0f} articles ({100 * evite / naif['invendus']:.0f} %), "
      f"soit {evite_eur:.0f} € sur {jours} jours ({evite / jours:.0f} articles/jour)")
print(f"Ruptures : {naif['ruptures']:.0f} (naïve) -> {ml['ruptures']:.0f} (MLlib)")

par_produit = (sim.groupBy("article").pivot("methode").agg(F.sum("invendus"))
               .withColumnRenamed("Méthode naïve", "invendus_naive")
               .withColumnRenamed("Prévision MLlib (GBT)", "invendus_mllib")
               .withColumn("invendus_evites", F.col("invendus_naive") - F.col("invendus_mllib"))
               .orderBy(F.col("invendus_evites").desc()))
print("\nProduits où le gaspillage évité est le plus grand :")
par_produit.show(8, truncate=False)

ecrire_csv_unique(bilan, os.path.join(RESULTATS, "gaspillage_evite.csv"))
ecrire_csv_unique(par_produit, os.path.join(RESULTATS, "gaspillage_par_produit.csv"))
import pandas as pd
pd.DataFrame([{"periode_debut": str(periode[0]), "periode_fin": str(periode[1]), "jours": jours,
               "invendus_evites": round(evite), "invendus_evites_pct": round(100 * evite / naif["invendus"], 1),
               "valeur_evitee_eur": round(evite_eur), "ruptures_evitees": round(naif["ruptures"] - ml["ruptures"]),
               "invendus_evites_par_jour": round(evite / jours, 1)}]).to_csv(
    os.path.join(RESULTATS, "gaspillage_synthese.csv"), index=False, encoding="utf-8")

# Graphique
noms = ["Méthode naïve", "Prévision MLlib (GBT)"]
fig, ax = plt.subplots(figsize=(8, 4.2))
x = range(len(noms))
ax.bar([i - 0.2 for i in x], [b[n]["invendus"] for n in noms], width=0.4, label="Invendus (gaspillage)", color="#c0504d")
ax.bar([i + 0.2 for i in x], [b[n]["ruptures"] for n in noms], width=0.4, label="Ruptures (ventes manquées)", color="#4f81bd")
ax.set_xticks(list(x))
ax.set_xticklabels(noms)
ax.set_ylabel(f"Articles sur {jours} jours")
ax.set_title(f"La prévision MLlib évite {evite:.0f} invendus ({evite_eur:.0f} €) en {jours} jours")
ax.legend()
ax.grid(axis="y", alpha=0.3)
fig.tight_layout()
fig.savefig(os.path.join(GRAPHIQUES, "gaspillage_evite.png"), dpi=120)

# MongoDB (si disponible)
try:
    from datetime import datetime, timezone
    from pymongo import MongoClient
    client = MongoClient(os.environ.get("MONGO_URI", "mongodb://localhost:27018"), serverSelectionTimeoutMS=3000)
    client.admin.command("ping")
    docs = [{**{k: (v.item() if hasattr(v, "item") else v) for k, v in r.asDict().items()},
             "periode_debut": str(periode[0]), "periode_fin": str(periode[1]), "jours": jours,
             "genere_le": datetime.now(timezone.utc)} for r in bilan.collect()]
    col = client["anti_gaspillage"]["gaspillage_evite"]
    col.delete_many({})
    col.insert_many(docs)
    print("Bilan enregistré dans MongoDB (collection gaspillage_evite).")
except Exception as e:
    print("MongoDB non joignable : bilan gardé en CSV seulement.", str(e)[:80])

spark.stop()
