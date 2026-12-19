"""Rebuild the semantic model from the clean (pre-measure) backup:
rename tables, hide technical columns, add measures + 'Complaint Theme' calculated table.
Usage: python rebuild_model.py <backup SemanticModel dir> <target SemanticModel dir>"""
import shutil
import sys
import uuid
from pathlib import Path

SRC, DST = Path(sys.argv[1]), Path(sys.argv[2])
NL = "\n"  # read_text() normalises CRLF -> LF

RENAME = {"olist_bi order_items": "Order Items", "olist_bi orders": "Orders", "olist_bi reviews": "Reviews",
          "olist_bi customer_360": "Customers", "olist_bi seller_360": "Sellers",
          "olist_bi daily_forecast": "Forecast", "olist_bi category": "Categories",
          "olist_bi dim_date": "Calendar", "olist_bi product": "Products"}

HIDE = {
    "Orders": ["customer_id", "customer_unique_id", "date_key", "in_analysis_window", "dq_timestamp_issue", "has_items"],
    "Order Items": ["order_id", "order_item_id", "product_id", "seller_id", "customer_unique_id", "date_key",
                    "in_analysis_window", "order_status", "order_purchase_timestamp", "shipping_limit_date"],
    "Reviews": ["review_id", "order_id", "customer_unique_id", "persona", "p_neg", "p_neu", "p_pos",
                "t_not_received", "t_late", "t_missing_partial", "t_wrong_item", "t_damaged_defect",
                "t_quality", "t_service", "t_refund_return"],
    "Customers": ["customer_zip_code_prefix", "lat", "lng"],
    "Sellers": ["seller_zip_code_prefix", "lat", "lng"],
    "Products": ["product_category_name", "category_key", "product_name_length"],
    "Calendar": ["date_key"],
}

O, I, R, C, S, F, K, P = "Orders", "'Order Items'", "Reviews", "Customers", "Sellers", "Forecast", "Categories", "Products"
BRL, BRL2 = r"\R\$\ #,0", r"\R\$\ #,0.00"
PCT, INT, DEC1, DEC2 = "0.0%", "#,0", "#,0.0", "#,0.00"
FROM2018 = "KEEPFILTERS(Forecast[forecast_date] >= DATE(2018, 1, 1))"
STATE = "Customers[customer_state]"
SELLER_REVIEWS = "TREATAS(VALUES('Order Items'[order_id]), Reviews[order_id])"  # seller -> its orders' reviews
SELLER_ORDERS = "TREATAS(VALUES('Order Items'[order_id]), Orders[order_id])"


def top10_states(measure):
    return f"VAR r = RANKX(ALLSELECTED({STATE}), [{measure}]) RETURN IF(r <= 10, [{measure}])"

THEMES = [("Not received", "Not received %", "t_not_received"), ("Late delivery", "Late delivery %", "t_late"),
          ("Missing / partial", "Missing / partial %", "t_missing_partial"),
          ("Damaged / defect", "Damaged / defect %", "t_damaged_defect"), ("Quality", "Quality %", "t_quality"),
          ("Wrong item", "Wrong item %", "t_wrong_item"), ("Service", "Service %", "t_service"),
          ("Refund / return", "Refund / return %", "t_refund_return")]

MEASURES = {
    "Orders": [
        ("Total Orders", f"COUNTROWS({O})", INT, "Sales"),
        ("Ordering Customers", f"DISTINCTCOUNT({O}[customer_unique_id])", INT, "Sales"),
        ("Delivered Orders", f"CALCULATE([Total Orders], {O}[is_delivered] = 1)", INT, "Delivery"),
        ("Late Orders", f"CALCULATE([Total Orders], {O}[is_late] = 1)", INT, "Delivery"),
        ("Late %", "DIVIDE([Late Orders], [Delivered Orders])", PCT, "Delivery"),
        ("Avg Delivery Days", f"AVERAGE({O}[delivery_days])", DEC1, "Delivery"),
        ("Avg Days vs Estimate", f"AVERAGE({O}[delay_days])", DEC1, "Delivery"),
        ("Late % (top 10 states)", top10_states("Late %"), PCT, "Top 10 states"),
    ],
    "Order Items": [
        ("Revenue", f"SUM({I}[item_total])", BRL, "Sales"),
        ("Revenue (top 15 categories)",
         f"VAR r = RANKX(ALLSELECTED({P}[category]), [Revenue]) RETURN IF(r <= 15, [Revenue])", BRL, "Sales"),
        ("Revenue (top 10 states)", top10_states("Revenue"), BRL, "Top 10 states"),
        ("Items Sold", f"COUNTROWS({I})", INT, "Sales"),
        ("AOV", "DIVIDE([Revenue], [Total Orders])", BRL2, "Sales"),
        ("Freight Share %", f"DIVIDE(SUM({I}[freight_value]), [Revenue])", PCT, "Sales"),
    ],
    "Reviews": [
        ("Total Reviews", f"COUNTROWS({R})", INT, "Reviews"),
        ("Avg Review Score", f"AVERAGE({R}[review_score])", DEC2, "Reviews"),
        ("1-2 Star %", f"DIVIDE(CALCULATE([Total Reviews], {R}[review_score] <= 2), [Total Reviews])", PCT, "Reviews"),
        ("Reviews with Text", f"CALCULATE([Total Reviews], {R}[has_text] = 1)", INT, "Reviews"),
        ("Negative Text %", f"DIVIDE(CALCULATE([Total Reviews], {R}[sentiment] = \"negative\"), [Reviews with Text])", PCT, "Reviews"),
        *[(m, f"DIVIDE(SUM({R}[{c}]), [Reviews with Text])", PCT, "Complaint themes") for _, m, c in THEMES],
        ("Theme Mention %", "SWITCH(SELECTEDVALUE('Complaint Theme'[Theme]), "
         + ", ".join(f'"{t}", [{m}]' for t, m, _ in THEMES) + ")", PCT, "Complaint themes"),
    ],
    "Customers": [
        ("Total Customers", f"COUNTROWS({C})", INT, "Customers"),
        ("Repeat Customer %", f"AVERAGE({C}[is_repeat])", PCT, "Customers"),
        ("Avg Lifetime Spend", f"AVERAGE({C}[lifetime_spend])", BRL2, "Customers"),
        ("CLV 12m (calibrated)", f"SUM({C}[clv_12m_calibrated])", BRL, "Customers"),
        ("Avg CLV 12m", f"AVERAGE({C}[clv_12m_calibrated])", BRL2, "Customers"),
        ("Retention Targets", f"CALCULATE([Total Customers], {C}[retention_target] = 1)", INT, "Customers"),
        ("Retention Targets (top 10 states)", top10_states("Retention Targets"), INT, "Top 10 states"),
        ("Selected State", f'SELECTEDVALUE({STATE}, "All states")', None, "Tooltip"),
    ],
    "Sellers": [
        ("Sellers Scored", f"CALCULATE(COUNTROWS({S}), NOT ISBLANK({S}[reviewed_orders]))", INT, "Sellers"),
        ("Flagged Sellers", f"CALCULATE(COUNTROWS({S}), {S}[action] IN {{\"Review product listings / quality\", \"Review shipping & carrier\"}})", INT, "Sellers"),
        ("Seller Orders", f"DISTINCTCOUNT({I}[order_id])", INT, "Seller detail"),
        ("Seller Revenue", "[Revenue]", BRL, "Seller detail"),
        ("Seller Reviews", f"CALCULATE([Total Reviews], {SELLER_REVIEWS})", INT, "Seller detail"),
        ("Seller Avg Review", f"CALCULATE([Avg Review Score], {SELLER_REVIEWS})", DEC2, "Seller detail"),
        ("Seller Negative Text %", f"CALCULATE([Negative Text %], {SELLER_REVIEWS})", PCT, "Seller detail"),
        ("Seller Theme %", f"CALCULATE([Theme Mention %], {SELLER_REVIEWS})", PCT, "Seller detail"),
        ("Seller Late %", f"CALCULATE([Late %], {SELLER_ORDERS})", PCT, "Seller detail"),
        ("Seller ID", f'SELECTEDVALUE({S}[seller_id], "Several sellers")', None, "Seller detail"),
        ("Seller Location", f'SELECTEDVALUE({S}[seller_city], "-") & ", " & SELECTEDVALUE({S}[seller_state], "-")', None, "Seller detail"),
        ("Seller Primary Issue", f'SELECTEDVALUE({S}[primary_issue], "-")', None, "Seller detail"),
        ("Seller Action", f'SELECTEDVALUE({S}[action], "-")', None, "Seller detail"),
    ],
    "Forecast": [
        ("Actual Orders", f"SUM({F}[actual_orders])", INT, "Forecast"),
        ("Forecast Orders", f"SUM({F}[forecast_orders])", INT, "Forecast"),
        ("Forecast Lower", f"SUM({F}[yhat_lower])", INT, "Forecast"),
        ("Forecast Upper", f"SUM({F}[yhat_upper])", INT, "Forecast"),
        ("Actual", f"CALCULATE([Actual Orders], {FROM2018})", INT, "Forecast chart"),
        ("Prophet forecast", f"CALCULATE([Forecast Orders], {FROM2018})", INT, "Forecast chart"),
        ("Lower 80%", f"CALCULATE([Forecast Lower], {FROM2018})", INT, "Forecast chart"),
        ("Upper 80%", f"CALCULATE([Forecast Upper], {FROM2018})", INT, "Forecast chart"),
        ("Forecast Black Friday 2018", f"CALCULATE([Forecast Orders], {F}[forecast_date] = DATE(2018, 11, 23))", INT, "Forecast"),
        ("Forecast Nov 2018", f"CALCULATE([Forecast Orders], {F}[forecast_date] >= DATE(2018, 11, 1), {F}[forecast_date] <= DATE(2018, 11, 30))", INT, "Forecast"),
        ("Actual Nov 2017", f"CALCULATE([Actual Orders], {F}[forecast_date] >= DATE(2017, 11, 1), {F}[forecast_date] <= DATE(2017, 11, 30))", INT, "Forecast"),
    ],
    "Categories": [
        ("Category Revenue 2018", f"SUM({K}[revenue_2018])", BRL, "Inventory"),
        # thousands, so values stay below 100,000 and render the same in every locale (en-IN groups 7,47,717)
        ("Revenue 2018 (R$ K)", "DIVIDE([Category Revenue 2018], 1000)", DEC1, "Inventory"),
        ("AX Categories", f"CALCULATE(COUNTROWS({K}), {K}[abc_xyz] = \"AX\")", INT, "Inventory"),
        ("AX Revenue Share %", f"DIVIDE(CALCULATE([Category Revenue 2018], {K}[abc_xyz] = \"AX\"), CALCULATE([Category Revenue 2018], ALL({K})))", PCT, "Inventory"),
    ],
}


def q(name):
    return name if name.replace("_", "").isalnum() else "'" + name.replace("'", "''") + "'"


def rw(path, fn):
    txt = path.read_text(encoding="utf-8")
    path.write_text(fn(txt), encoding="utf-8", newline="")


def rename_all(txt):
    for old, new in RENAME.items():
        txt = txt.replace(old, new)
    return txt


# 1) fresh copy of the clean model definition + diagram layout
shutil.rmtree(DST / "definition")
shutil.copytree(SRC / "definition", DST / "definition")
shutil.copy2(SRC / "diagramLayout.json", DST / "diagramLayout.json")
cache = DST / ".pbi" / "cache.abf"
if cache.exists():
    cache.unlink()  # stale: table names changed, data is reloaded by Refresh

tables = DST / "definition" / "tables"
# 2) rename tables everywhere
for f in list(tables.glob("*.tmdl")) + [DST / "definition" / "model.tmdl", DST / "definition" / "relationships.tmdl",
                                         DST / "diagramLayout.json"]:
    rw(f, rename_all)
for old, new in RENAME.items():
    (tables / f"{old}.tmdl").rename(tables / f"{new}.tmdl")

# 3) hide technical columns
for table, cols in HIDE.items():
    path = tables / f"{table}.tmdl"
    lines = path.read_text(encoding="utf-8").split(NL)
    out, cur = [], None
    for l in lines:
        out.append(l)
        if l.startswith("\tcolumn "):
            cur = l[len("\tcolumn "):].strip().strip("'")
        elif cur and l.startswith("\t\tdataType:"):
            if cur in cols:
                out.append("\t\tisHidden")
            cur = None
    path.write_text(NL.join(out), encoding="utf-8", newline="")

# 4) measures
for table, measures in MEASURES.items():
    path = tables / f"{table}.tmdl"
    lines = path.read_text(encoding="utf-8").split(NL)
    pos = next(i for i, l in enumerate(lines) if l.startswith("\tlineageTag:")) + 1
    block = []
    for name, expr, fmt, folder in measures:
        block += ["", f"\tmeasure {q(name)} = {expr}"] + ([f"\t\tformatString: {fmt}"] if fmt else []) \
                 + [f"\t\tdisplayFolder: {folder}"]
    lines[pos:pos] = block
    if table == "Sellers":  # calculated column: short seller id for tables and the drill-through
        part = next(i for i, l in enumerate(lines) if l.startswith("\tpartition "))
        lines[part:part] = [f"\tcolumn seller_short = LEFT({S}[seller_id], 8)", "\t\tdataType: string",
                            f"\t\tlineageTag: {uuid.uuid4()}", "\t\tsummarizeBy: none", ""]
    path.write_text(NL.join(lines), encoding="utf-8", newline="")

# 5) 'Complaint Theme' calculated table
rows = ", ".join('{"%s"}' % t for t, _, _ in THEMES)
(tables / "Complaint Theme.tmdl").write_text(NL.join([
    "table 'Complaint Theme'", f"\tlineageTag: {uuid.uuid4()}", "",
    "\tcolumn Theme", "\t\tdataType: string", f"\t\tlineageTag: {uuid.uuid4()}", "\t\tsummarizeBy: none",
    "\t\tisNameInferred", "\t\tsourceColumn: [Theme]", "",
    "\tpartition 'Complaint Theme' = calculated", "\t\tmode: import",
    f'\t\tsource = DATATABLE("Theme", STRING, {{{rows}}})', ""]), encoding="utf-8", newline="")
rw(DST / "definition" / "model.tmdl",
   lambda t: t.replace("ref table 'Sellers'", "ref table 'Sellers'" + NL + "ref table 'Complaint Theme'"))

print("tables:", sorted(p.stem for p in tables.glob("*.tmdl") if not p.stem.startswith(("Local", "DateTable"))))
print("measures:", sum(len(v) for v in MEASURES.values()))
