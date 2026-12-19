"""Génère les objets Kibana (Lens + tableau de bord) : JSON pour l'API et fichier .ndjson."""
import json

objs = []


def col_terms(field, label, size, order_col, direction="desc"):
    return {"label": label, "dataType": "string", "operationType": "terms", "sourceField": field,
            "isBucketed": True, "scale": "ordinal",
            "params": {"size": size, "orderBy": {"type": "column", "columnId": order_col},
                       "orderDirection": direction, "otherBucket": False, "missingBucket": False}}


def col_metric(op, field, label, kql=None, fmt=None):
    c = {"label": label, "customLabel": True, "dataType": "number", "operationType": op,
         "sourceField": field, "isBucketed": False, "scale": "ratio", "params": {"emptyAsNull": True}}
    if op == "unique_count":
        c["params"] = {"emptyAsNull": True}
    if kql:
        c["filter"] = {"query": kql, "language": "kuery"}
    if fmt:
        c["params"]["format"] = fmt
    return c


def col_date(interval="1d", label="Date"):
    return {"label": label, "customLabel": True, "dataType": "date", "operationType": "date_histogram",
            "sourceField": "@timestamp", "isBucketed": True, "scale": "interval",
            "params": {"interval": interval, "includeEmptyRows": False, "dropPartials": False}}


def col_terms_label(field, label, size, order_col, direction="desc"):
    c = col_terms(field, label, size, order_col, direction)
    c["customLabel"] = True
    return c


def lens(oid, title, index, viz_type, columns, order, visualization):
    objs.append({
        "type": "lens", "id": oid,
        "attributes": {
            "title": title, "description": "", "visualizationType": viz_type,
            "state": {
                "datasourceStates": {"formBased": {"layers": {"l1": {
                    "columns": columns, "columnOrder": order, "incompleteColumns": {}}}}},
                "visualization": visualization,
                "query": {"query": "", "language": "kuery"}, "filters": [],
                "internalReferences": [], "adHocDataViews": {}},
        },
        "references": [{"type": "index-pattern", "id": index, "name": "indexpattern-datasource-layer-l1"}],
    })
    return oid


def metric(oid, title, index, col):
    return lens(oid, title, index, "lnsMetric", {"m": col}, ["m"],
                {"layerId": "l1", "layerType": "data", "metricAccessor": "m"})


def xy(oid, title, index, columns, order, x, ys, series="line", split=None, horizontal=False):
    layer = {"layerId": "l1", "layerType": "data", "seriesType": series, "xAccessor": x,
             "accessors": ys, "position": "top", "showGridlines": False}
    if split:
        layer["splitAccessor"] = split
    return lens(oid, title, index, "lnsXY", columns, order, {
        "legend": {"isVisible": True, "position": "bottom"}, "valueLabels": "hide",
        "preferredSeriesType": series, "layers": [layer],
        "axisTitlesVisibilitySettings": {"x": True, "yLeft": True, "yRight": True}})


def table(oid, title, index, columns, order):
    return lens(oid, title, index, "lnsDatatable", columns, order, {
        "layerId": "l1", "layerType": "data", "columns": [{"columnId": c} for c in order]})


EUR = {"id": "number", "params": {"decimals": 0, "suffix": " €"}}

# ----------------------------------------------------------------- panneaux
p = []
p.append((metric("ag-kpi-quantite", "Articles vendus (Logstash)", "ag-ventes",
                 col_metric("sum", "quantite", "Articles vendus")), 12, 6))
p.append((metric("ag-kpi-ca", "Chiffre d'affaires", "ag-ventes",
                 col_metric("sum", "chiffre_affaires", "Chiffre d'affaires", fmt=EUR)), 12, 6))
p.append((metric("ag-kpi-tickets", "Nombre de tickets", "ag-ventes",
                 col_metric("unique_count", "ticket_number", "Tickets de caisse")), 12, 6))
p.append((metric("ag-kpi-mae", "Erreur moyenne du meilleur modèle (MAE GBT)", "ag-metriques",
                 col_metric("min", "MAE", "MAE du modèle GBT (unités/jour)",
                            kql='modele : "Gradient-Boosted Trees"')), 12, 6))

p.append((xy("ag-ventes-jour", "Ventes quotidiennes", "ag-ventes",
             {"x": col_date("1d"), "y": col_metric("sum", "quantite", "Quantité vendue")},
             ["x", "y"], "x", ["y"], "line"), 32, 13))
p.append((xy("ag-top-produits", "Top 10 des produits les plus vendus", "ag-ventes",
             {"x": col_terms_label("article", "Produit", 10, "y"),
              "y": col_metric("sum", "quantite", "Quantité vendue")},
             ["x", "y"], "x", ["y"], "bar_horizontal"), 16, 13))

heat_cols = {"x": {"label": "Heure", "customLabel": True, "dataType": "number", "operationType": "range",
                   "sourceField": "heure", "isBucketed": True, "scale": "interval",
                   "params": {"type": "histogram", "maxBars": 24, "includeEmptyRows": False,
                              "ranges": [{"from": 0, "to": 1000, "label": ""}]}},
             "y": {**col_terms_label("jour_semaine", "Jour", 7, "y", "asc"),
                   "params": {"size": 7, "orderBy": {"type": "alphabetical", "fallback": True},
                              "orderDirection": "asc", "otherBucket": False, "missingBucket": False}},
             "v": col_metric("sum", "quantite", "Quantité vendue")}
p.append((lens("ag-heatmap", "Quand vend-on ? (heure × jour de la semaine)", "ag-ventes", "lnsHeatmap",
               heat_cols, ["x", "y", "v"],
               {"shape": "heatmap", "layerId": "l1", "layerType": "data", "xAccessor": "x", "yAccessor": "y",
                "valueAccessor": "v",
                "legend": {"isVisible": True, "position": "right", "type": "heatmap_legend"},
                "gridConfig": {"type": "heatmap_grid", "isCellLabelVisible": False, "isYAxisLabelVisible": True,
                               "isXAxisLabelVisible": True, "isYAxisTitleVisible": True,
                               "isXAxisTitleVisible": True}}), 24, 13))

p.append((xy("ag-reel-vs-prevision", "Ventes réelles vs prévisions (période de test)", "ag-previsions",
             {"x": col_date("1d"),
              "r": col_metric("sum", "quantite_vendue", "Ventes réelles"),
              "m": col_metric("sum", "prevision", "Prévision MLlib (GBT)"),
              "n": col_metric("sum", "prevision_reference", "Méthode naïve")},
             ["x", "r", "m", "n"], "x", ["r", "m", "n"], "line"), 24, 13))

p.append((xy("ag-modeles", "Comparaison des modèles (plus bas = meilleur)", "ag-metriques",
             {"x": col_terms_label("modele", "Modèle", 5, "a", "asc"),
              "a": col_metric("max", "MAE", "MAE"), "b": col_metric("max", "RMSE", "RMSE")},
             ["x", "a", "b"], "x", ["a", "b"], "bar_horizontal"), 20, 13))
p.append((xy("ag-erreurs-produits", "Erreur par produit : modèle vs méthode naïve (MAE)", "ag-erreurs",
             {"x": col_terms_label("article", "Produit", 8, "v"),
              "a": col_metric("max", "MAE", "MAE modèle GBT"),
              "b": col_metric("max", "MAE_reference", "MAE méthode naïve"),
              "v": col_metric("max", "ventes_moyennes_test", "Ventes moyennes")},
             ["x", "a", "b", "v"], "x", ["a", "b"], "bar"), 28, 13))

p.append((table("ag-reco-table", "Recommandations pour le lendemain (J+1)", "ag-recommandations",
                {"a": col_terms_label("article", "Produit", 49, "p"),
                 "p": col_metric("max", "prevision", "Demande prévue"),
                 "c": col_metric("max", "quantite_cible", "Quantité cible"),
                 "q": col_metric("max", "quantite_a_preparer", "À préparer"),
                 "r": col_metric("max", "reduction_proposee", "Réduction (%)")},
                ["a", "p", "c", "q", "r"]), 24, 16))
p.append((table("ag-reguliers-table", "Produits aux ventes les plus régulières (CV croissant)", "ag-regularite",
                {"a": col_terms_label("article", "Produit", 15, "cv", "asc"),
                 "m": col_metric("max", "moyenne_quotidienne", "Moyenne / jour"),
                 "cv": col_metric("min", "coefficient_variation", "Coefficient de variation")},
                ["a", "m", "cv"]), 24, 16))

# ----------------------------------------------------------------- disposition
panels, refs = [], []
x = y = 0
ligne_h = 0
for i, (oid, w, h) in enumerate(p, 1):
    if x + w > 48:
        x, y = 0, y + ligne_h
        ligne_h = 0
    pid = f"p{i}"
    cfg = {"enhancements": {}}
    if oid == "ag-reel-vs-prevision":
        cfg["timeRange"] = {"from": "2022-07-01T00:00:00.000Z", "to": "2022-10-01T00:00:00.000Z"}
    panels.append({"type": "lens", "panelIndex": pid, "gridData": {"x": x, "y": y, "w": w, "h": h, "i": pid},
                   "embeddableConfig": cfg, "panelRefName": f"panel_{pid}"})
    refs.append({"name": f"{pid}:panel_{pid}", "type": "lens", "id": oid})
    x += w
    ligne_h = max(ligne_h, h)

objs.append({
    "type": "dashboard", "id": "ag-dashboard",
    "attributes": {
        "title": "Anti-gaspillage — Big Data (ELK)",
        "description": "Ventes de la boulangerie (Logstash) et résultats Spark MLlib : prévisions, recommandations, modèles.",
        "panelsJSON": json.dumps(panels),
        "optionsJSON": json.dumps({"useMargins": True, "syncColors": False, "syncCursor": True,
                                   "syncTooltips": False, "hidePanelTitles": False}),
        "timeRestore": True, "timeFrom": "2021-01-01T00:00:00.000Z", "timeTo": "2022-10-02T00:00:00.000Z",
        "refreshInterval": {"pause": True, "value": 0},
        "kibanaSavedObjectMeta": {"searchSourceJSON": json.dumps(
            {"query": {"query": "", "language": "kuery"}, "filter": []})},
    },
    "references": refs,
})

json.dump(objs, open("/home/claude/elk/kibana_objets.json", "w"), ensure_ascii=False)
with open("/home/claude/elk/tableau_de_bord_kibana.ndjson", "w") as f:
    for o in objs:
        f.write(json.dumps(o, ensure_ascii=False) + "\n")
print(len(objs), "objets")
