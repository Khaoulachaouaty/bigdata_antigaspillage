# Script exécuté par « odoo-bin shell » (variable env fournie par Odoo). Écrit par Claude.
# Remplit Odoo avec 90 jours de ventes 2026 « rejouées » depuis le dataset de la boulangerie :
# les quantités sont celles vendues le même jour de la semaine en 2022 (décalage de 1533 jours = 219 semaines).
# - 1 commande de vente confirmée par jour (origine REJEU-DATASET), 8 produits
# - les livraisons générées sont annulées : le stock (lots de baguettes) n'est PAS modifié
import csv
import os
from collections import defaultdict
from datetime import date, datetime, timedelta

CSV_VENTES = os.environ.get('AG_CSV_VENTES',
    r'C:\Users\khaou\Desktop\projet-anti-gaspillage\resultats\ventes_par_produit_date.csv')
CSV_PRIX = os.environ.get('AG_CSV_PRIX',
    r'C:\Users\khaou\Desktop\projet-anti-gaspillage\resultats\ventes_par_produit.csv')
FIN = date(2026, 12, 11)          # dernier jour rejoué (hier)
NB_JOURS = 90
DECALAGE = timedelta(days=1533)   # 2026-12-11 (vendredi) <- 2022-09-30 (vendredi)
ORIGINE = 'REJEU-DATASET'

PRODUITS = [  # article du dataset, code Odoo, nom Odoo
    ('TRADITIONAL BAGUETTE', 'BAG-001', 'Traditional Baguette'),
    ('CROISSANT', 'CRO-001', 'Croissant'),
    ('PAIN AU CHOCOLAT', 'PC-001', 'Pain au chocolat'),
    ('BAGUETTE', 'BAG-002', 'Baguette'),
    ('BANETTE', 'BAN-001', 'Banette'),
    ('COUPE', 'COU-001', 'Coupe'),
    ('CEREAL BAGUETTE', 'BAG-003', 'Cereal Baguette'),
    ('SPECIAL BREAD', 'SPE-001', 'Special Bread'),
]

print("===== DONNEES ODOO 2026 (ventes rejouees depuis le dataset) =====")
SO = env['sale.order']
if SO.search_count([('origin', '=', ORIGINE)]):
    raise SystemExit("ARRET : des commandes %s existent deja (%s). Rien n'a ete modifie."
                     % (ORIGINE, SO.search_count([('origin', '=', ORIGINE)])))

# 1. Produits (existants gardés tels quels, nouveaux créés en consommables)
prix = {}
with open(CSV_PRIX, encoding='utf-8') as f:
    for r in csv.DictReader(f):
        prix[r['article']] = float(r['prix_moyen'])
produits = {}
for article, code, nom in PRODUITS:
    p = env['product.product'].search([('default_code', '=', code)], limit=1)
    if not p:
        p = env['product.product'].create({'name': nom, 'default_code': code, 'detailed_type': 'consu',
                                           'list_price': round(prix.get(article, 1.0), 2), 'sale_ok': True})
        print("Produit cree :", p.display_name, "prix", p.lst_price)
    else:
        print("Produit existant :", p.display_name, "prix", p.lst_price)
    produits[article] = p

# 2. Quantités historiques
ventes = defaultdict(dict)
with open(CSV_VENTES, encoding='utf-8') as f:
    for r in csv.DictReader(f):
        if r['article'] in produits:
            ventes[r['date']][r['article']] = float(r['quantite_vendue'])

client = env['res.partner'].search([('name', '=', 'Caisse boutique (ventes rejouees)')], limit=1) \
    or env['res.partner'].create({'name': 'Caisse boutique (ventes rejouees)'})
liste_publique = env['product.pricelist'].search([('id', '!=', env.ref('anti_gaspillage.pricelist_anti_gaspillage').id)], limit=1)

# 3. Une commande confirmée par jour
stock_avant = produits['TRADITIONAL BAGUETTE'].qty_available
nb_cmd = nb_lignes = 0
for i in range(NB_JOURS):
    jour = FIN - timedelta(days=NB_JOURS - 1 - i)
    source = (jour - DECALAGE).isoformat()
    lignes = [(0, 0, {'product_id': produits[a].id, 'product_uom_qty': q})
              for a, q in sorted(ventes.get(source, {}).items()) if q > 0]
    if not lignes:
        continue  # boulangerie fermée ce jour-là dans le dataset
    so = SO.create({'partner_id': client.id, 'pricelist_id': liste_publique.id, 'origin': ORIGINE,
                    'client_order_ref': 'Ventes du %s (rejouees du %s)' % (jour, source),
                    'date_order': datetime(jour.year, jour.month, jour.day, 17, 0), 'order_line': lignes})
    so.action_confirm()
    so.write({'date_order': datetime(jour.year, jour.month, jour.day, 17, 0)})
    so.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel')).action_cancel()
    nb_cmd += 1
    nb_lignes += len(lignes)
    if nb_cmd % 15 == 0:
        env.cr.commit()
        print("  ...", nb_cmd, "commandes")

stock_apres = produits['TRADITIONAL BAGUETTE'].qty_available
print("Commandes creees :", nb_cmd, "| lignes :", nb_lignes, "| du", FIN - timedelta(days=NB_JOURS - 1), "au", FIN)
print("Stock Traditional Baguette avant/apres :", stock_avant, "/", stock_apres)
if stock_apres != stock_avant:
    env.cr.rollback()
    raise SystemExit("ARRET : le stock a change, annulation.")
env.cr.commit()
print("OK : donnees 2026 enregistrees, stock inchange.")
