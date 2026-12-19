
import pandas as pd
import matplotlib.pyplot as plt

# 1. Charger les données
df = pd.read_csv("data/bakery_sales.csv")

# 2. Nettoyer les données
df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce")
df["date"] = pd.to_datetime(df["date"], errors="coerce")

df = df.dropna(subset=["date", "Quantity"])

# 3. Extraire le jour de la semaine
df["jour"] = df["date"].dt.day_name()

# 4. Extraire le mois
df["mois"] = df["date"].dt.month

# 5. Ventes par jour de la semaine
ventes_jours = df.groupby("jour")["Quantity"].sum()

ordre_jours = [
    "Monday", "Tuesday", "Wednesday",
    "Thursday", "Friday", "Saturday", "Sunday"
]

ventes_jours = ventes_jours.reindex(ordre_jours)

print("Ventes par jour de la semaine :")
print(ventes_jours)

# 6. Ventes par mois
ventes_mois = df.groupby("mois")["Quantity"].sum()

print("\nVentes par mois :")
print(ventes_mois)

# 7. Graphique des ventes par jour
ventes_jours.plot(
    kind="bar",
    title="Ventes par jour de la semaine"
)

plt.xlabel("Jour")
plt.ylabel("Quantité vendue")
plt.tight_layout()
plt.show()

# 8. Graphique des ventes par mois
ventes_mois.plot(
    kind="bar",
    title="Ventes par mois"
)

plt.xlabel("Mois")
plt.ylabel("Quantité vendue")
plt.tight_layout()
plt.show()
