# odoo-bin shell : envoi du stock et des ventes Odoo vers MongoDB (boucle du soir). Écrit par Claude.
n_stock, n_ventes = env['anti.gaspillage.export'].exporter()
env.cr.commit()
print("EXPORT OK : %s lignes de stock, %s lignes de vente envoyees dans MongoDB" % (n_stock, n_ventes))
