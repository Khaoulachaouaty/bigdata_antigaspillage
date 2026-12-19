"""Panneaux Kibana « gaspillage évité » ajoutés au tableau principal."""
import json
objs = []
def lens(oid, title, idx, vt, cols, order, vis):
    objs.append({"type": "lens", "id": oid, "attributes": {"title": title, "description": "", "visualizationType": vt,
        "state": {"datasourceStates": {"formBased": {"layers": {"l1": {"columns": cols, "columnOrder": order, "incompleteColumns": {}}}}},
                  "visualization": vis, "query": {"query": "", "language": "kuery"}, "filters": [], "internalReferences": [], "adHocDataViews": {}}},
        "references": [{"type": "index-pattern", "id": idx, "name": "indexpattern-datasource-layer-l1"}]})
def num(f, label, suffix=None):
    c = {"label": label, "customLabel": True, "dataType": "number", "operationType": "max", "sourceField": f,
         "isBucketed": False, "scale": "ratio", "params": {"emptyAsNull": True}}
    if suffix: c["params"]["format"] = {"id": "number", "params": {"decimals": 0, "suffix": suffix}}
    return c
S, G = "ag-gaspillage-synthese", "ag-gaspillage"
for oid, t, f, lab, suf in [("ga-evites", "Invendus évités par MLlib (3 mois de test)", "invendus_evites", "Articles non jetés", None),
                            ("ga-pct", "Baisse des invendus", "invendus_evites_pct", "Invendus en moins", " %"),
                            ("ga-eur", "Valeur du gaspillage évité", "valeur_evitee_eur", "Gaspillage évité", " €"),
                            ("ga-ruptures", "Ruptures évitées", "ruptures_evitees", "Ventes manquées en moins", None)]:
    lens(oid, t, S, "lnsMetric", {"m": num(f, lab, suf)}, ["m"], {"layerId": "l1", "layerType": "data", "metricAccessor": "m"})
lens("ga-methodes", "Invendus et ruptures : méthode naïve vs prévision MLlib (90 jours)", G, "lnsXY",
     {"x": {"label": "Méthode", "customLabel": True, "dataType": "string", "operationType": "terms", "sourceField": "methode",
            "isBucketed": True, "scale": "ordinal", "params": {"size": 3, "orderBy": {"type": "column", "columnId": "i"},
            "orderDirection": "desc", "otherBucket": False, "missingBucket": False}},
      "i": num("invendus", "Invendus (gaspillage)"), "r": num("ruptures", "Ruptures (ventes manquées)")},
     ["x", "i", "r"],
     {"legend": {"isVisible": True, "position": "bottom"}, "valueLabels": "show", "preferredSeriesType": "bar",
      "layers": [{"layerId": "l1", "layerType": "data", "seriesType": "bar", "xAccessor": "x", "accessors": ["i", "r"],
                  "position": "top", "showGridlines": False}]})
md = {"type": "visualization", "panelIndex": "g0", "gridData": {"x": 0, "y": 71, "w": 48, "h": 4, "i": "g0"},
      "embeddableConfig": {"hidePanelTitles": True, "enhancements": {}, "savedVis": {"id": "", "title": "", "description": "",
        "type": "markdown", "params": {"fontSize": 12, "openLinksInNewTab": False,
        "markdown": "### ♻️ Gaspillage évité (script Spark 09)\nSimulation sur les 3 mois de test : production = prévision + 0,5 × MAE, comparée aux ventes réelles, pour la méthode naïve et pour MLlib."},
        "uiState": {}, "data": {"aggs": [], "searchSource": {"query": {"query": "", "language": "kuery"}, "filter": []}}}}}
panneaux = [md]; refs = []
place = [("ga-evites", 0, 75, 12, 7), ("ga-pct", 12, 75, 12, 7), ("ga-eur", 24, 75, 12, 7), ("ga-ruptures", 36, 75, 12, 7), ("ga-methodes", 0, 82, 48, 13)]
for i, (oid, x, y, w, h) in enumerate(place, 1):
    pid = f"g{i}"
    panneaux.append({"type": "lens", "panelIndex": pid, "gridData": {"x": x, "y": y, "w": w, "h": h, "i": pid},
                     "embeddableConfig": {"enhancements": {}}, "panelRefName": f"panel_{pid}"})
    refs.append({"name": f"{pid}:panel_{pid}", "type": "lens", "id": oid})
print(json.dumps({"objets": objs, "panneaux": panneaux, "refs": refs}, ensure_ascii=False))
