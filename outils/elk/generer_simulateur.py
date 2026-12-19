"""Génère le tableau de bord Kibana « Simulateur anti-gaspillage » (+ lien depuis le tableau principal)."""
import json

IDX = "ag-simulateur"
objs = []


def lens_metric(oid, title, col):
    objs.append({"type": "lens", "id": oid, "attributes": {
        "title": title, "description": "", "visualizationType": "lnsMetric",
        "state": {"datasourceStates": {"formBased": {"layers": {"l1": {
            "columns": {"m": col}, "columnOrder": ["m"], "incompleteColumns": {}}}}},
            "visualization": {"layerId": "l1", "layerType": "data", "metricAccessor": "m"},
            "query": {"query": "", "language": "kuery"}, "filters": [],
            "internalReferences": [], "adHocDataViews": {}}},
        "references": [{"type": "index-pattern", "id": IDX, "name": "indexpattern-datasource-layer-l1"}]})
    return oid


def num(op, field, label, suffix=None):
    c = {"label": label, "customLabel": True, "dataType": "number", "operationType": op, "sourceField": field,
         "isBucketed": False, "scale": "ratio", "params": {"emptyAsNull": True}}
    if suffix:
        c["params"]["format"] = {"id": "number", "params": {"decimals": 0, "suffix": suffix}}
    return c


texte = {"label": "Conseil", "customLabel": True, "dataType": "string", "operationType": "last_value",
         "sourceField": "conseil", "isBucketed": False, "scale": "ordinal",
         "params": {"sortField": "@timestamp", "showArrayValues": True}}

tuiles = [
    (lens_metric("ag-sim-prevision", "Demande prévue demain (MLlib)", num("max", "prevision", "Demande prévue")), 12),
    (lens_metric("ag-sim-stock", "Stock restant (% de la demande prévue)", num("max", "pourcentage_stock", "Stock / demande", " %")), 12),
    (lens_metric("ag-sim-preparer", "Quantité à préparer", num("max", "quantite_a_preparer", "À préparer")), 12),
    (lens_metric("ag-sim-reduction", "Réduction à proposer sur le stock",
                 num("max", "reduction_proposee", "Réduction", " %")), 12),
]
conseil = lens_metric("ag-sim-conseil", "Conseil", texte)

markdown = """### 🧮 Simulateur anti-gaspillage
Choisis **un produit**, **tape le stock restant** (le même nombre dans les 2 cases, ex. 250 et 250) et choisis **sa date de péremption**.

**Règles appliquées (calculées par Spark, script 07) :**
- Quantité cible = prévision MLlib + 0,5 × erreur moyenne (MAE) du produit
- À préparer = quantité cible − stock restant
- Surplus qui périme aujourd'hui ou demain → **−30 %** (ou **−50 %** si le surplus dépasse la moitié de la demande)

[⬅ Retour au tableau de bord principal](#/view/ag-dashboard) · [Simulateur à saisie libre (Streamlit)](http://localhost:8501)"""


def panneau_markdown(pid, grid, md):
    return {"type": "visualization", "panelIndex": pid, "gridData": {**grid, "i": pid},
            "embeddableConfig": {"hidePanelTitles": True, "enhancements": {}, "savedVis": {
                "id": "", "title": "", "description": "", "type": "markdown",
                "params": {"fontSize": 12, "openLinksInNewTab": False, "markdown": md},
                "uiState": {}, "data": {"aggs": [], "searchSource": {
                    "query": {"query": "", "language": "kuery"}, "filter": []}}}}}


panels, refs = [], []
x = 0
for i, (oid, w) in enumerate(tuiles, 1):
    pid = f"t{i}"
    panels.append({"type": "lens", "panelIndex": pid, "gridData": {"x": x, "y": 0, "w": w, "h": 8, "i": pid},
                   "embeddableConfig": {"enhancements": {}}, "panelRefName": f"panel_{pid}"})
    refs.append({"name": f"{pid}:panel_{pid}", "type": "lens", "id": oid})
    x += w
panels.append({"type": "lens", "panelIndex": "t5", "gridData": {"x": 0, "y": 8, "w": 48, "h": 6, "i": "t5"},
               "embeddableConfig": {"enhancements": {}}, "panelRefName": "panel_t5"})
refs.append({"name": "t5:panel_t5", "type": "lens", "id": conseil})
panels.append(panneau_markdown("t6", {"x": 0, "y": 14, "w": 48, "h": 11}, markdown))


def controle(cid, ordre, champ, titre, defaut):
    return {"order": ordre, "width": "medium", "grow": True, "type": "optionsListControl",
            "explicitInput": {"id": cid, "dataViewId": IDX, "fieldName": champ, "title": titre,
                              "singleSelect": True, "selectedOptions": [defaut],
                              "searchTechnique": "prefix", "sort": {"by": "_key", "direction": "asc"}}}


controles = {
    "c1": controle("c1", 0, "article", "Produit", "TRADITIONAL BAGUETTE"),
    "c2": {"order": 1, "width": "medium", "grow": True, "type": "rangeSliderControl",
           "explicitInput": {"id": "c2", "dataViewId": IDX, "fieldName": "stock_restant",
                             "title": "Stock restant (tape la quantite dans les 2 cases)",
                             "value": ["250", "250"], "step": 1}},
    "c3": controle("c3", 2, "peremption", "Péremption du stock", "2 - périme demain"),
}
for cid in controles:
    refs.append({"name": f"controlGroup_{cid}:optionsListDataView", "type": "index-pattern", "id": IDX})

objs.append({"type": "dashboard", "id": "ag-simulateur-dashboard", "attributes": {
    "title": "Simulateur anti-gaspillage (Kibana)",
    "description": "Scénarios calculés par Spark (stock x péremption) pour chaque produit prévu par MLlib.",
    "panelsJSON": json.dumps(panels, ensure_ascii=False),
    "optionsJSON": json.dumps({"useMargins": True, "syncColors": False, "syncCursor": True,
                               "syncTooltips": False, "hidePanelTitles": False}),
    "controlGroupInput": {
        "controlStyle": "oneLine", "chainingSystem": "HIERARCHICAL", "showApplySelections": False,
        "ignoreParentSettingsJSON": json.dumps({"ignoreFilters": False, "ignoreQuery": False,
                                                "ignoreTimerange": False, "ignoreValidations": False}),
        "panelsJSON": json.dumps(controles, ensure_ascii=False)},
    "timeRestore": True, "timeFrom": "2022-09-30T00:00:00.000Z", "timeTo": "2022-10-02T00:00:00.000Z",
    "refreshInterval": {"pause": True, "value": 0},
    "kibanaSavedObjectMeta": {"searchSourceJSON": json.dumps({"query": {"query": "", "language": "kuery"}, "filter": []})}},
    "references": refs})

# Lien depuis le tableau principal : panneau texte ajouté en bas
lien = panneau_markdown("p13", {"x": 0, "y": 61, "w": 48, "h": 5},
                        "### 🧮 [Ouvrir le simulateur anti-gaspillage (Kibana)](#/view/ag-simulateur-dashboard)\n"
                        "Choisir un produit, un stock restant et une péremption → quantité à préparer et réduction proposée.")
json.dump({"objets": objs, "panneau_lien": lien}, open("/home/claude/elk/simulateur_objets.json", "w"), ensure_ascii=False)
with open("/home/claude/elk/simulateur_kibana.ndjson", "w") as f:
    for o in objs:
        f.write(json.dumps(o, ensure_ascii=False) + "\n")
print("ok", len(objs))
