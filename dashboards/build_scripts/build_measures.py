"""Insert DAX measures into the PBIP semantic model (TMDL). Re-run safe: removes previously inserted block."""
import sys
from pathlib import Path

TABLES = Path(sys.argv[1])  # ...SemanticModel/definition/tables

O, I, R, C, S, F, K = ("'olist_bi orders'", "'olist_bi order_items'", "'olist_bi reviews'",
                       "'olist_bi customer_360'", "'olist_bi seller_360'", "'olist_bi daily_forecast'",
                       "'olist_bi category'")
BRL = r"\R\$\ #,0"
BRL2 = r"\R\$\ #,0.00"
PCT, INT, DEC1, DEC2 = "0.0%", "#,0", "#,0.0", "#,0.00"

MEASURES = {
    "olist_bi orders": [
        ("Orders", f"COUNTROWS({O})", INT, "Sales"),
        ("Ordering Customers", f"DISTINCTCOUNT({O}[customer_unique_id])", INT, "Sales"),
        ("Delivered Orders", f"CALCULATE([Orders], {O}[is_delivered] = 1)", INT, "Delivery"),
        ("Late Orders", f"CALCULATE([Orders], {O}[is_late] = 1)", INT, "Delivery"),
        ("Late %", "DIVIDE([Late Orders], [Delivered Orders])", PCT, "Delivery"),
        ("Avg Delivery Days", f"AVERAGE({O}[delivery_days])", DEC1, "Delivery"),
        ("Avg Days vs Estimate", f"AVERAGE({O}[delay_days])", DEC1, "Delivery"),
    ],
    "olist_bi order_items": [
        ("Revenue", f"SUM({I}[item_total])", BRL, "Sales"),
        ("Items Sold", f"COUNTROWS({I})", INT, "Sales"),
        ("AOV", "DIVIDE([Revenue], [Orders])", BRL2, "Sales"),
        ("Freight Share %", f"DIVIDE(SUM({I}[freight_value]), [Revenue])", PCT, "Sales"),
    ],
    "olist_bi reviews": [
        ("Reviews", f"COUNTROWS({R})", INT, "Reviews"),
        ("Avg Review Score", f"AVERAGE({R}[review_score])", DEC2, "Reviews"),
        ("1-2 Star %", f"DIVIDE(CALCULATE([Reviews], {R}[review_score] <= 2), [Reviews])", PCT, "Reviews"),
        ("Reviews with Text", f"CALCULATE([Reviews], {R}[has_text] = 1)", INT, "Reviews"),
        ("Negative Text %", f"DIVIDE(CALCULATE([Reviews], {R}[sentiment] = \"negative\"), [Reviews with Text])", PCT, "Reviews"),
        ("Not received %", f"DIVIDE(SUM({R}[t_not_received]), [Reviews with Text])", PCT, "Complaint themes"),
        ("Late delivery %", f"DIVIDE(SUM({R}[t_late]), [Reviews with Text])", PCT, "Complaint themes"),
        ("Missing / partial %", f"DIVIDE(SUM({R}[t_missing_partial]), [Reviews with Text])", PCT, "Complaint themes"),
        ("Wrong item %", f"DIVIDE(SUM({R}[t_wrong_item]), [Reviews with Text])", PCT, "Complaint themes"),
        ("Damaged / defect %", f"DIVIDE(SUM({R}[t_damaged_defect]), [Reviews with Text])", PCT, "Complaint themes"),
        ("Quality %", f"DIVIDE(SUM({R}[t_quality]), [Reviews with Text])", PCT, "Complaint themes"),
        ("Service %", f"DIVIDE(SUM({R}[t_service]), [Reviews with Text])", PCT, "Complaint themes"),
        ("Refund / return %", f"DIVIDE(SUM({R}[t_refund_return]), [Reviews with Text])", PCT, "Complaint themes"),
    ],
    "olist_bi customer_360": [
        ("Customers", f"COUNTROWS({C})", INT, "Customers"),
        ("Repeat Customer %", f"AVERAGE({C}[is_repeat])", PCT, "Customers"),
        ("Avg Lifetime Spend", f"AVERAGE({C}[lifetime_spend])", BRL2, "Customers"),
        ("CLV 12m (calibrated)", f"SUM({C}[clv_12m_calibrated])", BRL, "Customers"),
        ("Avg CLV 12m", f"AVERAGE({C}[clv_12m_calibrated])", BRL2, "Customers"),
        ("Retention Targets", f"CALCULATE([Customers], {C}[retention_target] = 1)", INT, "Customers"),
    ],
    "olist_bi seller_360": [
        ("Sellers Scored", f"CALCULATE(COUNTROWS({S}), NOT ISBLANK({S}[reviewed_orders]))", INT, "Sellers"),
        ("Flagged Sellers", f"CALCULATE(COUNTROWS({S}), {S}[action] IN {{\"Review product listings / quality\", \"Review shipping & carrier\"}})", INT, "Sellers"),
    ],
    "olist_bi daily_forecast": [
        ("Actual Orders", f"SUM({F}[actual_orders])", INT, "Forecast"),
        ("Forecast Orders", f"SUM({F}[forecast_orders])", INT, "Forecast"),
        ("Forecast Lower", f"SUM({F}[yhat_lower])", INT, "Forecast"),
        ("Forecast Upper", f"SUM({F}[yhat_upper])", INT, "Forecast"),
        ("Forecast Black Friday 2018", f"CALCULATE([Forecast Orders], {F}[forecast_date] = DATE(2018, 11, 23))", INT, "Forecast"),
        ("Forecast Nov 2018", f"CALCULATE([Forecast Orders], {F}[forecast_date] >= DATE(2018, 11, 1), {F}[forecast_date] <= DATE(2018, 11, 30))", INT, "Forecast"),
        ("Actual Nov 2017", f"CALCULATE([Actual Orders], {F}[forecast_date] >= DATE(2017, 11, 1), {F}[forecast_date] <= DATE(2017, 11, 30))", INT, "Forecast"),
    ],
    "olist_bi category": [
        ("Category Revenue 2018", f"SUM({K}[revenue_2018])", BRL, "Inventory"),
        ("AX Categories", f"CALCULATE(COUNTROWS({K}), {K}[abc_xyz] = \"AX\")", INT, "Inventory"),
        ("AX Revenue Share %", f"DIVIDE(CALCULATE([Category Revenue 2018], {K}[abc_xyz] = \"AX\"), CALCULATE([Category Revenue 2018], ALL({K})))", PCT, "Inventory"),
    ],
}


def q(name: str) -> str:
    return name if name.replace("_", "").isalnum() else "'" + name.replace("'", "''") + "'"


for table, measures in MEASURES.items():
    path = TABLES / f"{table}.tmdl"
    raw = path.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.split(nl)
    assert not any(l.startswith("\tmeasure ") for l in lines), f"{table}: already has measures, restore backup first"
    # insert after the table header + its lineageTag line
    pos = next(i for i, l in enumerate(lines) if l.startswith("\tlineageTag:")) + 1
    block = []
    for name, expr, fmt, folder in measures:
        block += ["", f"\tmeasure {q(name)} = {expr}", f"\t\tformatString: {fmt}", f"\t\tdisplayFolder: {folder}"]
    lines[pos:pos] = block
    path.write_text(nl.join(lines), encoding="utf-8", newline="")
    print(f"{table}: {len(measures)} measures")
