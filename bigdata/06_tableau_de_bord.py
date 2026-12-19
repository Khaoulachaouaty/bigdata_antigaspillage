"""
06_tableau_de_bord.py — Tableau de bord anti-gaspillage (Streamlit + MongoDB).

Lit les résultats stockés dans MongoDB par le script 05 et les présente :
  1. indicateurs et performances des modèles
  2. ventes réelles vs prévisions (par produit)
  3. recommandations pour le lendemain
  4. simulateur : stock restant + péremption -> quantité à préparer + réduction

Lancement (Ubuntu/WSL, racine du projet, venv activé, MongoDB démarré) :
    streamlit run bigdata/06_tableau_de_bord.py
Puis ouvrir http://localhost:8501 dans le navigateur Windows.
"""

import math
import os

import pandas as pd
import streamlit as st
from pymongo import MongoClient

URI = os.environ.get("MONGO_URI", "mongodb://localhost:27018")
FACTEUR_MARGE = 0.5     # même règle que le script 04

st.set_page_config(page_title="Anti-gaspillage — Big Data", page_icon="🥖", layout="wide")


@st.cache_resource
def connexion():
    return MongoClient(URI, serverSelectionTimeoutMS=3000)["anti_gaspillage"]


@st.cache_data(ttl=60)
def charger(collection):
    docs = list(connexion()[collection].find({}, {"_id": 0, "genere_le": 0}))
    return pd.DataFrame(docs)


try:
    connexion().command("ping")
except Exception as e:
    st.error(f"MongoDB n'est pas joignable ({URI}). Lance DEMARRER_MONGODB.bat puis recharge la page.\n\n{e}")
    st.stop()

reco = charger("recommandations")
prev = charger("previsions")
perf = charger("performances_modeles")
erreurs = charger("erreurs_par_produit")
reguliers = charger("produits_reguliers")

st.title("🥖 Réduction du gaspillage alimentaire — prévisions Big Data")
st.caption("Données : French Bakery Daily Sales · Traitement : Apache Spark · "
           "Modèle : Spark MLlib · Stockage des résultats : MongoDB")

# ---------------------------------------------------------------------------
# 1. Indicateurs
# ---------------------------------------------------------------------------
meilleur = perf.sort_values("RMSE").iloc[0]
reference = perf[perf["modele"].str.startswith("Référence")].iloc[0]
gain = 100 * (1 - meilleur["MAE"] / reference["MAE"])

c1, c2, c3, c4 = st.columns(4)
c1.metric("Produits prévus", len(reco))
c2.metric("Meilleur modèle", meilleur["modele"].replace("Gradient-Boosted Trees", "GBT (MLlib)"))
c3.metric("Erreur moyenne MAE (unités/jour)", f"{meilleur['MAE']:.2f}")
c4.metric("Gain vs méthode naïve", f"{gain:.0f} %")

onglet1, onglet2, onglet3, onglet4 = st.tabs(
    ["📈 Prévisions", "📋 Recommandations J+1", "🧮 Simulateur anti-gaspillage", "📊 Modèles & régularité"])

# ---------------------------------------------------------------------------
# 2. Ventes réelles vs prévisions
# ---------------------------------------------------------------------------
with onglet1:
    produits = erreurs.sort_values("ventes_moyennes_test", ascending=False)["article"].tolist()
    choix = st.selectbox("Produit", produits, index=0)
    d = prev[prev["article"] == choix].sort_values("date").set_index("date")
    st.line_chart(
        d[["quantite_vendue", "prevision", "prevision_reference"]].rename(columns={
            "quantite_vendue": "Ventes réelles",
            "prevision": "Prévision MLlib",
            "prevision_reference": "Méthode naïve"}),
        height=380)
    e = erreurs[erreurs["article"] == choix].iloc[0]
    a, b, c = st.columns(3)
    a.metric("Ventes moyennes (test)", f"{e['ventes_moyennes_test']:.1f} / jour")
    b.metric("MAE du modèle", f"{e['MAE']:.2f}")
    c.metric("MAE méthode naïve", f"{e['MAE_reference']:.2f}",
             delta=f"{e['MAE'] - e['MAE_reference']:.2f}", delta_color="inverse")

# ---------------------------------------------------------------------------
# 3. Recommandations
# ---------------------------------------------------------------------------
with onglet2:
    if not reco.empty:
        st.subheader(f"Production recommandée pour le {pd.to_datetime(reco['date'].iloc[0]).date()}")
    st.dataframe(
        reco[["article", "prevision", "marge_securite", "quantite_cible", "stock_utilisable",
              "quantite_a_preparer", "reduction_proposee"]].rename(columns={
            "article": "Produit", "prevision": "Demande prévue", "marge_securite": "Marge",
            "quantite_cible": "Quantité cible", "stock_utilisable": "Stock utilisable",
            "quantite_a_preparer": "À préparer", "reduction_proposee": "Réduction (%)"}),
        hide_index=True, width="stretch", height=520)
    st.caption("Quantité cible = arrondi supérieur (prévision + 0,5 × MAE du produit). "
               "À préparer = quantité cible − stock encore utilisable.")

# ---------------------------------------------------------------------------
# 4. Simulateur
# ---------------------------------------------------------------------------
with onglet3:
    st.write("Saisis le stock restant d'un produit : le calcul applique les mêmes règles que le script Spark.")
    col_g, col_d = st.columns([1, 1])
    with col_g:
        p = st.selectbox("Produit ", reco.sort_values("prevision", ascending=False)["article"].tolist())
        ligne = reco[reco["article"] == p].iloc[0]
        stock = st.number_input("Stock encore utilisable (unités)", min_value=0, value=0, step=1)
        jours = st.number_input("Jours avant péremption de ce stock", min_value=0, value=1, step=1)
    prevision = float(ligne["prevision"])
    marge = round(FACTEUR_MARGE * float(ligne["MAE"]), 1)
    cible = math.ceil(prevision + marge)
    a_preparer = max(0, cible - stock)
    surplus = stock - prevision
    if surplus > 0 and jours <= 1:
        reduction = 50 if surplus > 0.5 * prevision else 30
    else:
        reduction = 0
    with col_d:
        st.metric("Demande prévue", f"{prevision:.1f}")
        st.metric("Quantité à préparer", a_preparer)
        st.metric("Réduction à proposer sur le stock", f"{reduction} %")
    if reduction:
        st.warning(f"Risque d'invendus : environ {surplus:.0f} unités de trop qui périment dans "
                   f"{jours} jour(s). Proposer −{reduction} % pour les écouler.")
    elif surplus > 0:
        st.info("Stock supérieur à la demande, mais il reste plusieurs jours avant péremption : "
                "pas de réduction nécessaire aujourd'hui, ne pas produire.")
    else:
        st.success("Pas de surplus prévu : préparer la quantité indiquée.")

# ---------------------------------------------------------------------------
# 5. Modèles et régularité
# ---------------------------------------------------------------------------
with onglet4:
    st.subheader("Comparaison des modèles (période de test : 3 derniers mois)")
    st.bar_chart(perf.set_index("modele")[["MAE", "RMSE"]], height=320)
    st.dataframe(perf, hide_index=True, width="stretch")
    st.subheader("Produits aux ventes les plus régulières (coefficient de variation croissant)")
    st.dataframe(
        reguliers.sort_values("coefficient_variation")[
            ["article", "moyenne_quotidienne", "ecart_type", "jours_observes",
             "jours_sans_vente", "coefficient_variation"]].head(15),
        hide_index=True, width="stretch")
