
import pandas as pd
import matplotlib.pyplot as plt

# 1. Charger les données
df = pd.read_csv("data/bakery_sales.csv")

# 2. Nettoyer les quantités
df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce")

# 3. Nettoyer les prix
df["unit_price"] = (
    df["unit_price"]
    .astype(str)
    .str.replace("€", "", regex=False)
    .str.replace(",", ".", regex=False)
    .str.strip()
)

df["unit_price"] = pd.to_numeric(
    df["unit_price"], errors="coerce"
)

# Supprimer les lignes incomplètes nécessaires à l'analyse
df = df.dropna(subset=["date", "article", "Quantity", "unit_price"])

# 4. Calculer le chiffre d'affaires
df["chiffre_affaires"] = df["Quantity"] * df["unit_price"]

# 5. Quantité vendue par produit
ventes_produits = (
    df.groupby("article")["Quantity"]
    .sum()
    .sort_values(ascending=False)
)

print("Top 10 des produits les plus vendus :")
print(ventes_produits.head(10))

# 6. Chiffre d'affaires par produit
ca_produits = (
    df.groupby("article")["chiffre_affaires"]
    .sum()
    .sort_values(ascending=False)
)

print("\nTop 10 des produits par chiffre d'affaires :")
print(ca_produits.head(10))

# 7. Quantité vendue par jour
df["date"] = pd.to_datetime(df["date"])

ventes_jour = df.groupby("date")["Quantity"].sum()

print("\nVentes quotidiennes :")
print(ventes_jour.head(10))

# 8. Graphique des 10 produits les plus vendus
ventes_produits.head(10).sort_values().plot(
    kind="barh",
    title="Top 10 des produits les plus vendus"
)

plt.xlabel("Quantité vendue")
plt.ylabel("Produit")
plt.tight_layout()
plt.show()
