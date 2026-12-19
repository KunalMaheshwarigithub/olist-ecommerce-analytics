"""Generate the 4 report pages (PBIR) + custom theme for olist_dashboard.Report. Overwrites the pages folder.
Usage: python build_report.py <...\\olist_dashboard.Report>"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

REPORT = Path(sys.argv[1])
DEF, PAGES = REPORT / "definition", REPORT / "definition" / "pages"
VIS_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.14.0/schema.json"
PAGE_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
W, H = 1920, 1080
BLUE, ORANGE, GREY, INK, MUTED, PAGE_BG, LINE = "#257de0", "#f47230", "#9c9c9c", "#191919", "#5c5c5c", "#F3F5F8", "#E3E6EA"
ORD, ITM, REV, CUS, SEL, FC, CAT, DT, PRD, THM = ("Orders", "Order Items", "Reviews", "Customers", "Sellers",
                                                 "Forecast", "Categories", "Calendar", "Products", "Complaint Theme")

# grid
HEADER_H = 72
KPI_Y, KPI_H = 142, 102
R1_Y, R2_Y, ROW_H = 260, 668, 392
COL = [(20, 600), (640, 600), (1260, 640)]  # x, width of the 3 columns


def uid(*parts):
    return hashlib.md5("|".join(map(str, parts)).encode()).hexdigest()[:20]


def lit(v):
    if isinstance(v, bool):
        s = "true" if v else "false"
    elif isinstance(v, (int, float)):
        s = f"{v}D"
    else:
        s = "'" + str(v).replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": s}}}


def color(hex_):
    return {"solid": {"color": lit(hex_)}}


def M(entity, name):
    return {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": name}},
            "queryRef": f"{entity}.{name}", "nativeQueryRef": name}


def Col(entity, name, display=None):
    p = {"field": {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": name}},
         "queryRef": f"{entity}.{name}", "nativeQueryRef": name}
    if display:
        p["displayName"] = display
    return p


def card_frame(title=None):
    o = {"background": [{"properties": {"show": lit(True), "color": color("#FFFFFF"), "transparency": lit(0)}}],
         "border": [{"properties": {"show": lit(True), "color": color(LINE), "radius": lit(10)}}],
         "dropShadow": [{"properties": {"show": lit(False)}}]}
    if title:
        o["title"] = [{"properties": {"show": lit(True), "text": lit(title), "fontSize": lit(12), "bold": lit(True),
                                      "fontColor": color(INK)}}]
        o["subTitle"] = [{"properties": {"show": lit(False)}}]
    return o


def visual(page, vtype, pos, roles=None, sort=None, objects=None, container=None, filters=None, key=""):
    x, y, w, h = pos
    v = {"visualType": vtype, "drillFilterOtherVisuals": True}
    if roles:
        q = {"queryState": {r: {"projections": p} for r, p in roles.items()}}
        if sort:
            field, direction = sort
            q["sortDefinition"] = {"sort": [{"field": field["field"], "direction": direction}], "isDefaultSort": True}
        v["query"] = q
    if objects:
        v["objects"] = objects
    if container:
        v["visualContainerObjects"] = container
    out = {"$schema": VIS_SCHEMA, "name": uid(page, vtype, x, y, key),
           "position": {"x": x, "y": y, "z": 0, "height": h, "width": w, "tabOrder": 0}, "visual": v}
    if filters:
        out["filterConfig"] = {"filters": filters}
    return out


def run(value, size, col, bold=False):
    style = {"fontSize": f"{size}pt", "color": col}
    if bold:
        style["fontWeight"] = "bold"
    return {"value": value, "textStyle": style}


def text_runs(value, size, col, bold=False):
    return {"textRuns": [run(value, size, col, bold)]}


def header(page, title, insight, method, slicers=(), nav=True, back=False, label="Key insight"):
    """Dark title band + 'Key insight' line (the so-what) + a muted method line."""
    band = visual(page, "textbox", (0, 0, W, HEADER_H), key="band",
                  objects={"general": [{"properties": {"paragraphs": [text_runs(title, 20, "#FFFFFF", True)]}}]},
                  container={"background": [{"properties": {"show": lit(True), "color": color(INK), "transparency": lit(0)}}],
                             "padding": [{"properties": {"left": lit(20), "top": lit(12)}}]})
    sub = visual(page, "textbox", (20, HEADER_H + 4, W - 40, 64), key="sub",
                 objects={"general": [{"properties": {"paragraphs": [
                     {"textRuns": [run(label + "   ", 12, BLUE, True), run(insight, 12, INK)]},
                     text_runs(method, 10, MUTED)]}}]})
    out = [band, sub]
    if nav:
        out.append(visual(page, "pageNavigator", (520, 14, 820, 44), key="nav",
                          objects={"pages": [{"properties": {"showHiddenPages": lit(False),
                                                             "showTooltipPages": lit(False)}}]}))
    if back:
        out.append(visual(page, "actionButton", (W - 180, 16, 160, 40), key="back",
                          objects={"icon": [{"properties": {"shapeType": lit("back"), "lineColor": color("#FFFFFF")},
                                             "selector": {"id": "default"}}],
                                   "text": [{"properties": {"show": lit(True), "text": lit("Back"),
                                                            "fontColor": color("#FFFFFF")}, "selector": {"id": "default"}}]},
                          container={"visualLink": [{"properties": {"show": lit(True), "type": lit("Back")}}]}))
    for i, (entity, column, label) in enumerate(slicers):
        out.append(visual(page, "slicer", (W - 20 - (len(slicers) - i) * 280 + 20, 4, 260, 64),
                          roles={"Values": [Col(entity, column)]}, key=column,
                          objects={"data": [{"properties": {"mode": lit("Dropdown")}}],
                                   "header": [{"properties": {"show": lit(False)}}]},
                          container={"title": [{"properties": {"show": lit(True), "text": lit(label), "fontSize": lit(10),
                                                               "fontColor": color("#FFFFFF")}}],
                                     "background": [{"properties": {"show": lit(False)}}]}))
    return out


def kpi_row(page, items, filters=None):
    n, gap, left = len(items), 20, 20
    w = (W - 2 * left - (n - 1) * gap) // n
    out = []
    for i, (e, m) in enumerate(items):
        x = left + i * (w + gap)
        out.append(visual(page, "card", (x, KPI_Y, w, KPI_H), roles={"Values": [M(e, m)]}, key=m, filters=filters,
                          objects={"labels": [{"properties": {"fontSize": lit(26), "color": color(INK)}}],
                                   "categoryLabels": [{"properties": {"fontSize": lit(11), "color": color(MUTED)}}]},
                          container=card_frame()))
        out.append(visual(page, "textbox", (x + 16, KPI_Y, w - 32, 5), key="accent" + m,
                          container={"background": [{"properties": {"show": lit(True), "color": color(BLUE),
                                                                     "transparency": lit(0)}}],
                                     "border": [{"properties": {"show": lit(False)}}],
                                     "dropShadow": [{"properties": {"show": lit(False)}}],
                                     "visualHeader": [{"properties": {"show": lit(False)}}]}))
    return out


def chart(page, vtype, pos, cat, ys, title, sort=None, labels=True, legend=False, filters=None, extra=None, tooltip=None):
    objs = {"labels": [{"properties": {"show": lit(True), "color": color(MUTED)}}]} if labels else {}
    if legend:
        objs["legend"] = [{"properties": {"show": lit(True), "position": lit("Top")}}]
    if extra:
        objs.update(extra)
    roles = {"Category": [cat], "Y": ys} if cat else {"Y": ys}
    frame = card_frame(title)
    if tooltip:  # custom report-page tooltip
        frame["visualTooltip"] = [{"properties": {"show": lit(True), "type": lit("ReportPage"), "section": lit(tooltip),
                                                  "showChartSpecificTooltips": lit(False)}}]
    return visual(page, vtype, pos, roles=roles, sort=sort, objects=objs or None, container=frame, filters=filters)


def table(page, pos, cols, title, sort=None, filters=None, widths=None):
    """widths: pixel width per column, in column order, so the table fills its card."""
    objs = {"values": [{"properties": {"fontSize": lit(11)}}],
            "columnHeaders": [{"properties": {"fontSize": lit(11), "fontColor": color(INK)}}],
            "total": [{"properties": {"fontSize": lit(11)}}],
            "grid": [{"properties": {"rowPadding": lit(5)}}]}
    if widths:
        objs["columnWidth"] = [{"properties": {"value": lit(w)}, "selector": {"metadata": c["queryRef"]}}
                               for c, w in zip(cols, widths)]
    return visual(page, "tableEx", pos, roles={"Values": cols}, sort=sort, objects=objs, container=card_frame(title),
                  filters=filters)


def in_filter(entity, column, values, negate=False):
    cond = {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": column}}],
                   "Values": [[{"Literal": {"Value": "'" + v + "'"}}] for v in values]}}
    if negate:
        cond = {"Not": {"Expression": cond}}
    return {"name": uid("f", entity, column, negate), "type": "Categorical",
            "field": {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": column}},
            "filter": {"Version": 2, "From": [{"Name": "t", "Entity": entity, "Type": 0}],
                       "Where": [{"Condition": cond}]}}


def pos(col, row, span=1, rows=1):
    x = COL[col][0]
    w = COL[col + span - 1][0] + COL[col + span - 1][1] - x
    y = R1_Y if row == 0 else R2_Y
    h = ROW_H if rows == 1 else R2_Y + ROW_H - R1_Y
    return (x, y, w, h)


SEGMENTED = [in_filter(CUS, "persona", ["Not segmented"], negate=True)]
YEAR, STATE = (DT, "year", "Year"), (CUS, "customer_state", "Customer state")
ym = Col(DT, "year_month", "Month")
PAGES_SPEC = []  # (display name, visuals, extra page.json keys)
TOOLTIP_PAGE = uid("page", "State tooltip")
SELLER_PAGE = uid("page", "Seller detail")

# ---------- Page 1 ----------
p = "exec"
v = header(p, "Executive overview",
           "Revenue climbed through 2017, peaked at Black Friday (Nov 2017) and has plateaued near R$ 1M a month in 2018. "
           "Sao Paulo alone brings 37% of revenue.",
           "Olist marketplace, orders Jan 2017 - Aug 2018. Revenue = item price + freight (R$). Hover a state bar for its snapshot.",
           [YEAR, STATE])
v += kpi_row(p, [(ITM, "Revenue"), (ORD, "Total Orders"), (ITM, "AOV"), (REV, "Avg Review Score"), (ORD, "Late %")])
v += [chart(p, "lineChart", pos(0, 0, span=2), ym, [M(ITM, "Revenue")], "Monthly revenue", sort=(ym, "Ascending"), labels=False),
      chart(p, "clusteredBarChart", pos(2, 0, rows=2), Col(PRD, "category", "Category"), [M(ITM, "Revenue (top 15 categories)")],
            "Top 15 product categories by revenue", sort=(M(ITM, "Revenue (top 15 categories)"), "Descending")),
      chart(p, "clusteredBarChart", pos(0, 1), Col(CUS, "customer_state", "State"), [M(ITM, "Revenue (top 10 states)")],
            "Top 10 customer states by revenue", sort=(M(ITM, "Revenue (top 10 states)"), "Descending"), tooltip=TOOLTIP_PAGE),
      chart(p, "clusteredColumnChart", pos(1, 1), ym, [M(ORD, "Late %")], "Late delivery rate by month",
            sort=(ym, "Ascending"), labels=False)]
PAGES_SPEC.append(("Executive overview", v, {}))

# ---------- Page 2 ----------
p = "cust"
v = header(p, "Customers & retention",
           "97% of customers buy once, so retention is the lever, not acquisition. Loyal Repeaters are 2% of customers "
           "but are worth 3x the average 12-month CLV; 64% of the 3,691 retention targets are in SP.",
           "93k segmented customers. Personas = K-Means; 12-month CLV = BG/NBD + Gamma-Gamma, holdout-calibrated; "
           "retention targets = top decile of the repeat-purchase model.",
           [STATE])
v += kpi_row(p, [(CUS, "Total Customers"), (CUS, "Repeat Customer %"), (CUS, "CLV 12m (calibrated)"),
                 (CUS, "Avg CLV 12m"), (CUS, "Retention Targets")], filters=SEGMENTED)
persona = Col(CUS, "persona", "Persona")
v += [chart(p, "clusteredBarChart", pos(0, 0), persona, [M(CUS, "Total Customers")], "Customers by persona",
            sort=(M(CUS, "Total Customers"), "Descending"), filters=SEGMENTED),
      chart(p, "clusteredBarChart", pos(1, 0), persona, [M(CUS, "Avg CLV 12m")], "Average 12-month CLV by persona (R$)",
            sort=(M(CUS, "Avg CLV 12m"), "Descending"), filters=SEGMENTED),
      chart(p, "clusteredBarChart", pos(2, 0), Col(CUS, "rfm_segment", "RFM segment"), [M(CUS, "Total Customers")],
            "Customers by RFM segment", sort=(Col(CUS, "rfm_segment"), "Ascending"), filters=SEGMENTED),
      table(p, pos(0, 1, span=2),
            [Col(CUS, "rfm_segment", "RFM segment"), M(CUS, "Total Customers"), M(CUS, "Avg Lifetime Spend"),
             M(CUS, "Repeat Customer %"), M(CUS, "Avg CLV 12m"), M(CUS, "Retention Targets")],
            "RFM segment profile", sort=(Col(CUS, "rfm_segment"), "Ascending"), filters=SEGMENTED,
            widths=[330, 165, 175, 175, 150, 165]),
      chart(p, "clusteredBarChart", pos(2, 1), Col(CUS, "customer_state", "State"), [M(CUS, "Retention Targets (top 10 states)")],
            "Top 10 states by retention targets", sort=(M(CUS, "Retention Targets (top 10 states)"), "Descending"),
            tooltip=TOOLTIP_PAGE)]
PAGES_SPEC.append(("Customers & retention", v, {}))

# ---------- Page 3 ----------
p = "deliv"
v = header(p, "Delivery & reviews",
           "Logistics, not product, drives bad reviews: 'not received' and 'late' are the top two complaints, and the "
           "average score fell below 3.8 in Mar 2018, the month late deliveries hit 21%.",
           "Sentiment = XLM-R on 42k review texts; themes = Portuguese keyword taxonomy. "
           "Right-click a flagged seller > Drill through > Seller detail.",
           [YEAR, STATE])
v += kpi_row(p, [(ORD, "Avg Delivery Days"), (ORD, "Late %"), (REV, "Avg Review Score"), (REV, "1-2 Star %"),
                 (REV, "Negative Text %")])
v += [chart(p, "clusteredColumnChart", pos(0, 0), Col(REV, "review_score", "Stars"), [M(REV, "Total Reviews")],
            "Reviews by star rating", sort=(Col(REV, "review_score"), "Ascending")),
      chart(p, "lineChart", pos(1, 0), ym, [M(REV, "Avg Review Score")], "Average review score by month",
            sort=(ym, "Ascending"), labels=False),
      chart(p, "clusteredBarChart", pos(2, 0), Col(THM, "Theme", "Theme"), [M(REV, "Theme Mention %")],
            "Complaint themes (% of reviews with text)", sort=(M(REV, "Theme Mention %"), "Descending")),
      table(p, pos(0, 1, span=2),
            [Col(SEL, "seller_short", "Seller"), Col(SEL, "seller_state", "State"), Col(SEL, "reviewed_orders", "Reviewed orders"),
             Col(SEL, "avg_stars", "Avg stars"), Col(SEL, "pct_negative", "% negative"), Col(SEL, "pct_late", "% late"),
             Col(SEL, "primary_issue", "Primary issue"), Col(SEL, "action", "Action")],
            "Flagged sellers (30+ reviews), from the seller NLP scorecard", sort=(Col(SEL, "pct_negative"), "Descending"),
            filters=[in_filter(SEL, "action", ["Review product listings / quality", "Review shipping & carrier"])],
            widths=[120, 75, 150, 110, 120, 100, 135, 320]),
      chart(p, "clusteredBarChart", pos(2, 1), Col(CUS, "customer_state", "State"), [M(ORD, "Late % (top 10 states)")],
            "Top 10 states by late delivery rate", sort=(M(ORD, "Late % (top 10 states)"), "Descending"),
            tooltip=TOOLTIP_PAGE)]
PAGES_SPEC.append(("Delivery & reviews", v, {}))

# ---------- Page 4 ----------
p = "fcst"
v = header(p, "Forecast & inventory",
           "Black Friday 2018 is forecast at about 1,473 orders in one day, about 5x a normal day: plan capacity for "
           "1,250-1,500. 15 stable, high-revenue (AX) categories make up 75.5% of 2018 revenue.",
           "Prophet v2 (test WAPE 17.6% vs 23.4% seasonal-naive), 99 days past Aug 2018. "
           "ABC = share of 2018 revenue, XYZ = weekly demand variability (CV). 99.8% of SKUs are erratic, so plan at category level.")
v += kpi_row(p, [(FC, "Forecast Black Friday 2018"), (FC, "Forecast Nov 2018"), (FC, "Actual Nov 2017"),
                 (CAT, "AX Categories"), (CAT, "AX Revenue Share %")])
series = {"Actual": BLUE, "Prophet forecast": ORANGE, "Lower 80%": "#BDBDBD", "Upper 80%": "#BDBDBD"}
fc_style = {
    "dataPoint": [{"properties": {"fill": color(c)}, "selector": {"metadata": f"{FC}.{m}"}} for m, c in series.items()],
    "lineStyles": [{"properties": {"strokeWidth": lit(2)}}] + [
        {"properties": {"lineStyle": lit("dashed"), "strokeWidth": lit(1)}, "selector": {"metadata": f"{FC}.{m}"}}
        for m in ("Lower 80%", "Upper 80%")],
}
NO_NA = [in_filter(CAT, "abc_xyz", ["n/a"], negate=True)]
v += [chart(p, "lineChart", (20, R1_Y, W - 40, ROW_H), Col(FC, "forecast_date", "Date"),
            [M(FC, m) for m in series], "Daily orders 2018: actual vs Prophet v2 forecast (dashed = 80% interval)",
            sort=(Col(FC, "forecast_date"), "Ascending"), labels=False, legend=True, extra=fc_style),
      table(p, pos(0, 1, span=2),
            [Col(CAT, "category_key", "Category"), M(CAT, "Revenue 2018 (R$ K)"), Col(CAT, "cv_weekly", "Weekly CV"),
             Col(CAT, "abc", "ABC"), Col(CAT, "xyz", "XYZ"), Col(CAT, "abc_xyz", "Class")],
            "Category ABC-XYZ (2018 revenue in R$ thousands, weekly demand variability)",
            sort=(M(CAT, "Revenue 2018 (R$ K)"), "Descending"), filters=NO_NA,
            widths=[340, 230, 170, 130, 130, 150]),
      chart(p, "clusteredColumnChart", pos(2, 1), Col(CAT, "abc_xyz", "Class"), [M(CAT, "Category Revenue 2018")],
            "2018 revenue by ABC-XYZ class", sort=(Col(CAT, "abc_xyz"), "Ascending"), filters=NO_NA)]
PAGES_SPEC.append(("Forecast & inventory", v, {}))

# ---------- Seller detail (drill-through, hidden) ----------
p = "seller"
v = header(p, "Seller detail",
           "One seller's orders, reviews and complaint mix. Reached from Delivery & reviews: right-click a flagged seller "
           "> Drill through > Seller detail.",
           "Reviews are linked to the seller through the order ID. Use Back (top right) or Ctrl+click it in Desktop to return.",
           nav=False, back=True, label="How to use")
v += kpi_row(p, [(SEL, "Seller Orders"), (SEL, "Seller Revenue"), (SEL, "Seller Avg Review"), (SEL, "Seller Late %"),
                 (SEL, "Seller Negative Text %")])
v += [chart(p, "clusteredColumnChart", pos(0, 0), Col(REV, "review_score", "Stars"), [M(SEL, "Seller Reviews")],
            "Reviews by star rating", sort=(Col(REV, "review_score"), "Ascending")),
      chart(p, "clusteredColumnChart", pos(1, 0), ym, [M(SEL, "Seller Orders")], "Orders by month",
            sort=(ym, "Ascending"), labels=False),
      chart(p, "clusteredBarChart", pos(2, 0), Col(THM, "Theme", "Theme"), [M(SEL, "Seller Theme %")],
            "Complaint themes (% of this seller's reviews with text)", sort=(M(SEL, "Seller Theme %"), "Descending")),
      chart(p, "clusteredBarChart", pos(0, 1, span=2), Col(PRD, "category", "Category"), [M(SEL, "Seller Revenue")],
            "Revenue by product category", sort=(M(SEL, "Seller Revenue"), "Descending")),
      ]
# scorecard: four text cards in the bottom-right slot instead of one cramped multi-row card
x0, y0 = COL[2][0], R2_Y
for m, (x, y, w, h) in [("Seller ID", (x0, y0, 640, 118)), ("Seller Location", (x0, y0 + 136, 310, 118)),
                        ("Seller Primary Issue", (x0 + 330, y0 + 136, 310, 118)),
                        ("Seller Action", (x0, y0 + 272, 640, 120))]:
    v.append(visual(p, "card", (x, y, w, h), roles={"Values": [M(SEL, m)]}, key=m,
                    objects={"labels": [{"properties": {"fontSize": lit(16), "color": color(INK)}}],
                             "categoryLabels": [{"properties": {"fontSize": lit(11), "color": color(MUTED)}}]},
                    container=card_frame()))
seller_field = {"Column": {"Expression": {"SourceRef": {"Entity": SEL}}, "Property": "seller_short"}}
dt_filter = uid("dt", "seller_short")
PAGES_SPEC.append(("Seller detail", v, {
    "type": "Drillthrough", "visibility": "HiddenInViewMode",
    "pageBinding": {"name": uid("binding", "seller"), "type": "Drillthrough",
                    "parameters": [{"name": uid("param", "seller"), "boundFilter": dt_filter, "fieldExpr": seller_field}]},
    "filterConfig": {"filters": [{"name": dt_filter, "field": seller_field, "type": "Categorical",
                                  "howCreated": "Drillthrough"}]}}))

# ---------- State tooltip (hidden, 360 x 240) ----------
p = "tip"
TW, TH = 360, 240
tip_card = lambda m, x, y, w, h, size: visual(  # noqa: E731
    p, "card", (x, y, w, h), roles={"Values": [m]}, key=m["queryRef"],
    objects={"labels": [{"properties": {"fontSize": lit(size), "color": color(INK)}}],
             "categoryLabels": [{"properties": {"fontSize": lit(9), "color": color(MUTED)}}]})
v = [tip_card(M(CUS, "Selected State"), 10, 6, TW - 20, 62, 20),
     tip_card(M(ITM, "Revenue"), 10, 74, 165, 76, 16), tip_card(M(ORD, "Total Orders"), 185, 74, 165, 76, 16),
     tip_card(M(ORD, "Late %"), 10, 156, 165, 76, 16), tip_card(M(REV, "Avg Review Score"), 185, 156, 165, 76, 16)]
# same shape Power BI writes for "Allow use as tooltip" (no pageBinding, actual size)
PAGES_SPEC.append(("State tooltip", v, {
    "type": "Tooltip", "visibility": "HiddenInViewMode", "width": TW, "height": TH, "displayOption": "ActualSize"}))

# ---------- write ----------
if PAGES.exists():
    shutil.rmtree(PAGES)
PAGES.mkdir(parents=True)
order = []
for display, visuals, extra in PAGES_SPEC:
    pname = uid("page", display)
    order.append(pname)
    pdir = PAGES / pname
    (pdir / "visuals").mkdir(parents=True)
    page = {"$schema": PAGE_SCHEMA, "name": pname, "displayName": display, "displayOption": "FitToPage",
            "height": H, "width": W,
            "objects": {"background": [{"properties": {"color": color(PAGE_BG if not extra.get("type") == "Tooltip"
                                                                       else "#FFFFFF"), "transparency": lit(0)}}],
                        "outspace": [{"properties": {"color": color(PAGE_BG)}}]}}
    page.update(extra)
    (pdir / "page.json").write_text(json.dumps(page, indent=2))
    for z, vis in enumerate(visuals):
        vis["position"]["z"] = z * 1000
        vis["position"]["tabOrder"] = z * 1000
        vdir = pdir / "visuals" / vis["name"]
        vdir.mkdir()
        (vdir / "visual.json").write_text(json.dumps(vis, indent=2))
    print(f"{display}: {len(visuals)} visuals")
(PAGES / "pages.json").write_text(json.dumps({
    "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
    "pageOrder": order, "activePageName": order[0]}, indent=2))

theme = {"name": "Olist", "dataColors": [BLUE, ORANGE, GREY, "#BDBDBD", "#7fb2ee", "#f9a87f", MUTED, "#c6dcf6", INK, "#fcd2bd"],
         "foreground": INK, "foregroundNeutralSecondary": MUTED, "background": "#FFFFFF", "tableAccent": BLUE,
         "textClasses": {"callout": {"fontFace": "Segoe UI Semibold", "color": INK},
                         "title": {"fontFace": "Segoe UI Semibold", "fontSize": 12, "color": INK},
                         "header": {"fontFace": "Segoe UI Semibold", "fontSize": 11, "color": INK},
                         "label": {"fontFace": "Segoe UI", "fontSize": 10, "color": MUTED}}}
rr = REPORT / "StaticResources" / "RegisteredResources"
rr.mkdir(parents=True, exist_ok=True)
(rr / "OlistTheme.json").write_text(json.dumps(theme, indent=2))
rep = json.loads((DEF / "report.json").read_text())
base = rep["themeCollection"]["baseTheme"]
rep["themeCollection"]["customTheme"] = {"name": "OlistTheme.json", "reportVersionAtImport": base["reportVersionAtImport"],
                                         "type": "RegisteredResources"}
rep["resourcePackages"] = [r for r in rep["resourcePackages"] if r["name"] != "RegisteredResources"]
rep["resourcePackages"].append({"name": "RegisteredResources", "type": "RegisteredResources",
                                "items": [{"name": "OlistTheme.json", "path": "OlistTheme.json", "type": "CustomTheme"}]})
(DEF / "report.json").write_text(json.dumps(rep, indent=2))
print("theme registered")
