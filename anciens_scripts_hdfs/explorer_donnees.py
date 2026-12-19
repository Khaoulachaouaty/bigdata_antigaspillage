
import pandas as pd

# Charger le fichier CSV
df = pd.read_csv("data/bakery_sales.csv")

# Afficher les premières lignes
print("Premières ventes :")
print(df.head())

# Afficher les colonnes
print("\nColonnes :")
print(df.columns.tolist())

# Vérifier le nombre de lignes
print("\nNombre de ventes :", len(df))

# Vérifier les valeurs manquantes
print("\nValeurs manquantes :")
print(df.isnull().sum())

# Afficher les produits disponibles
print("\nProduits :")
print(df["article"].unique())
