# odoo-bin shell : import des recommandations Spark depuis MongoDB (boucle du soir). Écrit par Claude.
r = env['anti.gaspillage.prevision'].action_import_mongodb()
env.cr.commit()
print("IMPORT OK :", r['params']['message'])
