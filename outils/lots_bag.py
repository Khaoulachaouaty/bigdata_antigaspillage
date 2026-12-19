# Script exécuté par « odoo-bin shell » (variable env fournie par Odoo).
# Répartit les Traditional Baguettes sans lot dans 3 lots avec dates de péremption.
# Le stock total ne change pas : un seul ajustement d'inventaire équilibré.
from datetime import timedelta
from odoo import fields

print("===== LOTS ET PEREMPTION : [BAG-001] Traditional Baguette =====")
P = env['product.product'].search([('default_code', '=', 'BAG-001')], limit=1)
if not P:
    raise SystemExit("ARRET : produit BAG-001 introuvable")
Quant = env['stock.quant']
interne = [('product_id', '=', P.id), ('location_id.usage', '=', 'internal')]

avant = P.with_context(warehouse=False).qty_available
print("Stock total AVANT :", avant)
for q in Quant.search(interne):
    print("  ligne :", q.location_id.complete_name, "| lot :", q.lot_id.name or "(aucun)",
          "| en stock :", q.quantity, "| compté en attente :", q.inventory_quantity if q.inventory_quantity_set else "-")

sans_lot = Quant.search(interne + [('lot_id', '=', False), ('quantity', '>', 0)])
if len(sans_lot) != 1:
    raise SystemExit("ARRET : %s ligne(s) sans lot trouvée(s), il en faut exactement 1. Rien n'a été modifié." % len(sans_lot))
total = sans_lot.quantity
emplacement = sans_lot.location_id
REPARTITION = [('BAG-LOT-J0', 0, 20.0), ('BAG-LOT-J1', 1, 30.0), ('BAG-LOT-J5', 5, total - 50.0)]
if total != 108 or REPARTITION[-1][2] <= 0:
    raise SystemExit("ARRET : %s baguettes sans lot (108 attendues). Rien n'a été modifié." % total)

# 1. Annuler tout comptage en attente (le fameux 10 / -90), sans l'appliquer
en_attente = Quant.search(interne + [('inventory_quantity_set', '=', True)])
if en_attente:
    en_attente.action_clear_inventory_quantity()
    print("Comptage(s) en attente annulé(s) :", len(en_attente))

# 2. Activer la péremption sur le produit (durée de vie : 1 jour)
P.product_tmpl_id.write({'tracking': 'lot', 'use_expiration_date': True, 'expiration_time': 1})
print("Péremption activée sur le produit (durée de vie 1 jour)")

# 3. Créer les lots (fin de journée de la date de péremption)
maintenant = fields.Datetime.now()
fin_journee = maintenant.replace(hour=20, minute=0, second=0, microsecond=0)
lots = []
for nom, jours, qte in REPARTITION:
    lot = env['stock.lot'].search([('name', '=', nom), ('product_id', '=', P.id)], limit=1)
    if not lot:
        lot = env['stock.lot'].create({'name': nom, 'product_id': P.id, 'company_id': env.company.id})
    lot.write({'expiration_date': fin_journee + timedelta(days=jours)})
    lots.append((lot, qte))
    print("Lot", nom, "-> péremption", lot.expiration_date, "| quantité", qte)

# 4. Un seul ajustement équilibré : ligne sans lot -> 0, lots -> 20 / 30 / 58
a_appliquer = sans_lot
sans_lot.inventory_quantity = 0
for lot, qte in lots:
    q = Quant.with_context(inventory_mode=True).create({
        'product_id': P.id, 'location_id': emplacement.id, 'lot_id': lot.id, 'inventory_quantity': qte})
    a_appliquer |= q
a_appliquer.with_context(inventory_name="Anti-gaspillage : répartition des baguettes en lots").action_apply_inventory()

apres = P.with_context(warehouse=False).qty_available
print("\nStock total APRES :", apres)
for q in Quant.search(interne + [('quantity', '!=', 0)]):
    print("  ligne :", q.location_id.complete_name, "| lot :", q.lot_id.name or "(aucun)",
          "| péremption :", q.lot_id.expiration_date or "-", "| quantité :", q.quantity)
if apres != avant:
    env.cr.rollback()
    raise SystemExit("ARRET : le total a changé (%s -> %s). Annulation, rien n'est enregistré." % (avant, apres))
env.cr.commit()
print("OK : stock inchangé (%s), baguettes réparties en lots. Modifications enregistrées." % apres)
