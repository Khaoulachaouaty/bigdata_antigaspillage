"""Tableau de bord Kibana « Boucle Odoo ↔ Big Data (2026) »."""
import json
objs = []
def lens(oid, title, idx, vt, cols, order, vis):
    objs.append({"type": "lens", "id": oid, "attributes": {"title": title, "description": "", "visualizationType": vt,
        "state": {"datasourceStates": {"formBased": {"layers": {"l1": {"columns": cols, "columnOrder": order, "incompleteColumns": {}}}}},
                  "visualization": vis, "query": {"query": "", "language": "kuery"}, "filters": [],
                  "internalReferences": [], "adHocDataViews": {}}},
        "references": [{"type": "index-pattern", "id": idx, "name": "indexpattern-datasource-layer-l1"}]})
    return oid
def num(op, f, label):
    return {"label": label, "customLabel": True, "dataType": "number", "operationType": op, "sourceField": f,
            "isBucketed": False, "scale": "ratio", "params": {"emptyAsNull": True}}
def terms(f, label, size, order_col, direction="desc"):
    return {"label": label, "customLabel": True, "dataType": "string", "operationType": "terms", "sourceField": f,
            "isBucketed": True, "scale": "ordinal", "params": {"size": size, "orderBy": {"type": "column", "columnId": order_col},
            "orderDirection": direction, "otherBucket": False, "missingBucket": False}}
def metric(oid, title, idx, col):
    return lens(oid, title, idx, "lnsMetric", {"m": col}, ["m"], {"layerId": "l1", "layerType": "data", "metricAccessor": "m"})
V, R = "ag-ventes-odoo", "ag-reco-odoo"
p = []
p.append((metric("bo-ventes", "Articles vendus dans Odoo (sept.–déc. 2026)", V, num("sum", "quantite_vendue", "Articles vendus")), 12, 7))
p.append((metric("bo-stock", "Stock Odoo non périmé", R, num("sum", "stock_utilisable", "Stock non périmé")), 12, 7))
p.append((metric("bo-perime", "Stock Odoo périmé (à retirer)", R, num("sum", "stock_perime", "Stock périmé")), 12, 7))
p.append((metric("bo-preparer", "À préparer le 12/12/2026", R, num("sum", "quantite_a_preparer", "À préparer")), 12, 7))
date = {"label": "Date", "customLabel": True, "dataType": "date", "operationType": "date_histogram", "sourceField": "@timestamp",
        "isBucketed": True, "scale": "interval", "params": {"interval": "1d", "includeEmptyRows": False, "dropPartials": False}}
p.append((lens("bo-ventes-jour", "Ventes enregistrées dans Odoo, par jour et par produit", V, "lnsXY",
               {"x": date, "s": terms("article", "Produit", 8, "y"), "y": num("sum", "quantite_vendue", "Quantité vendue")},
               ["x", "s", "y"],
               {"legend": {"isVisible": True, "position": "right"}, "valueLabels": "hide", "preferredSeriesType": "line",
                "layers": [{"layerId": "l1", "layerType": "data", "seriesType": "line", "xAccessor": "x", "splitAccessor": "s",
                            "accessors": ["y"], "position": "top", "showGridlines": False}]}), 48, 14))
cols = {"a": terms("article", "Produit", 20, "p"), "p": num("max", "prevision", "Demande prévue (MLlib)"),
        "c": num("max", "quantite_cible", "Quantité cible"), "s": num("max", "stock_utilisable", "Stock non périmé"),
        "x": num("max", "stock_perime", "Stock périmé"), "q": num("max", "quantite_a_preparer", "À préparer"),
        "r": num("max", "reduction_proposee", "Réduction (%)")}
order = ["a", "p", "c", "s", "x", "q", "r"]
p.append((lens("bo-reco", "Recommandations pour le 12/12/2026 (stock réel Odoo)", R, "lnsDatatable", cols, order,
               {"layerId": "l1", "layerType": "data", "columns": [{"columnId": c} for c in order]}), 48, 13))
md = ("### 🔁 Boucle Odoo ↔ Big Data\n"
      "**Odoo** (bouton « 1. Envoyer stock et ventes au Big Data ») → **MongoDB** → **Spark MLlib** (script 08) → "
      "**MongoDB** → **Odoo** (bouton « 2. Importer depuis MongoDB ») et **Kibana** (Logstash).\n\n"
      "Ventes 2026 = ventes réelles de la boulangerie rejouées dans Odoo (même jour de la semaine en 2022, origine REJEU-DATASET). "
      "[⬅ Tableau de bord principal](#/view/ag-dashboard)")
panels = [{"type": "visualization", "panelIndex": "m0", "gridData": {"x": 0, "y": 0, "w": 48, "h": 6, "i": "m0"},
           "embeddableConfig": {"hidePanelTitles": True, "enhancements": {}, "savedVis": {"id": "", "title": "", "description": "",
             "type": "markdown", "params": {"fontSize": 12, "openLinksInNewTab": False, "markdown": md}, "uiState": {},
             "data": {"aggs": [], "searchSource": {"query": {"query": "", "language": "kuery"}, "filter": []}}}}}]
refs = []; x = 0; y = 6; lh = 0
for i, (oid, w, h) in enumerate(p, 1):
    if x + w > 48: x, y, lh = 0, y + lh, 0
    pid = f"b{i}"
    panels.append({"type": "lens", "panelIndex": pid, "gridData": {"x": x, "y": y, "w": w, "h": h, "i": pid},
                   "embeddableConfig": {"enhancements": {}}, "panelRefName": f"panel_{pid}"})
    refs.append({"name": f"{pid}:panel_{pid}", "type": "lens", "id": oid}); x += w; lh = max(lh, h)
objs.append({"type": "dashboard", "id": "ag-boucle-odoo", "attributes": {"title": "Boucle Odoo ↔ Big Data (2026)",
    "description": "Ventes et stock enregistrés dans Odoo, prévus par Spark MLlib, renvoyés à Odoo.",
    "panelsJSON": json.dumps(panels, ensure_ascii=False),
    "optionsJSON": json.dumps({"useMargins": True, "syncColors": False, "syncCursor": True, "syncTooltips": False, "hidePanelTitles": False}),
    "timeRestore": True, "timeFrom": "2026-09-01T00:00:00.000Z", "timeTo": "2026-12-14T00:00:00.000Z",
    "refreshInterval": {"pause": True, "value": 0},
    "kibanaSavedObjectMeta": {"searchSourceJSON": json.dumps({"query": {"query": "", "language": "kuery"}, "filter": []})}},
    "references": refs})
lien = {"type": "visualization", "panelIndex": "p14", "gridData": {"x": 0, "y": 66, "w": 48, "h": 5, "i": "p14"},
        "embeddableConfig": {"hidePanelTitles": True, "enhancements": {}, "savedVis": {"id": "", "title": "", "description": "",
          "type": "markdown", "params": {"fontSize": 12, "openLinksInNewTab": False,
          "markdown": "### 🔁 [Ouvrir la boucle Odoo ↔ Big Data (données Odoo 2026)](#/view/ag-boucle-odoo)\nVentes et stock enregistrés dans Odoo, prévisions Spark MLlib et quantités à préparer avec le stock réel."},
          "uiState": {}, "data": {"aggs": [], "searchSource": {"query": {"query": "", "language": "kuery"}, "filter": []}}}}}
open("boucle_objets.json", "w").write(json.dumps({"objets": objs, "lien": lien}, ensure_ascii=False))
with open("boucle_kibana.ndjson", "w") as f:
    for o in objs: f.write(json.dumps(o, ensure_ascii=False) + "\n")
