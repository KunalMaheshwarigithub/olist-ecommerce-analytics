import plotly.graph_objects as go
import streamlit as st

from common import show, BLUE, insight, load, style

st.title("Inventory planning (ABC-XYZ)")
cat, cm = load("categories_abc"), load("category_month")

insight("15 stable, high-revenue (AX) categories make up 75.5% of 2018 revenue. 99.8% of individual products "
        "sell too erratically to forecast, so plan stock at category level.")

POLICY = {
    "AX": "Continuous replenishment, tight safety stock, automate reorders",
    "AY": "Regular review with seasonal adjustment",
    "AZ": "Hold buffer stock, watch closely",
    "BX": "Periodic replenishment",
    "BY": "Periodic review, moderate safety stock",
    "BZ": "Order on demand where lead time allows",
    "CX": "Low-touch periodic orders",
    "CY": "Low-touch, consolidate suppliers",
    "CZ": "Make/order to order, consider delisting",
}

left, right = st.columns([1, 1])
with left:
    st.subheader("Share of 2018 revenue by class")
    total = cat.revenue_2018.sum()
    z, text = [], []
    for a in "ABC":
        row_z, row_t = [], []
        for x in "XYZ":
            sub = cat[(cat.abc == a) & (cat.xyz == x)]
            share = sub.revenue_2018.sum() / total
            row_z.append(share)
            row_t.append(f"<b>{a}{x}</b><br>{share:.1%}<br>{len(sub)} categories")
        z.append(row_z)
        text.append(row_t)
    fig = go.Figure(go.Heatmap(z=z, x=["X (stable)", "Y (variable)", "Z (erratic)"],
                               y=["A (top 80%)", "B (next 15%)", "C (last 5%)"],
                               text=text, texttemplate="%{text}", colorscale=[[0, "#eef4fc"], [1, BLUE]],
                               showscale=False, hovertemplate="%{y} / %{x}<br>%{z:.1%} of revenue<extra></extra>",
                               xgap=3, ygap=3))
    show(style(fig, 380).update_yaxes(autorange="reversed"))
    st.caption("ABC = cumulative share of 2018 revenue (A to 80%, B to 95%, C the rest); XYZ = coefficient of "
               "variation of weekly units (X < 0.5, Y 0.5-1, Z > 1).")
with right:
    st.subheader("Suggested policy")
    st.dataframe([{"Class": k, "Policy": v} for k, v in POLICY.items()], hide_index=True, width="stretch",
                 height=380)

st.subheader("Categories")
classes = st.multiselect("Class", sorted(cat.abc_xyz.unique()), default=["AX"])
view = cat[cat.abc_xyz.isin(classes)] if classes else cat
view = view.sort_values("revenue_2018", ascending=False)
st.dataframe(view[["category_key", "abc_xyz", "revenue_2018", "units_2018", "cv_weekly"]],
             hide_index=True, width="stretch",
             column_config={"category_key": "Category", "abc_xyz": "Class",
                            "revenue_2018": st.column_config.NumberColumn("2018 revenue (R$)", format="%,.0f"),
                            "units_2018": st.column_config.NumberColumn("2018 units", format="%,d"),
                            "cv_weekly": st.column_config.NumberColumn("Weekly CV", format="%.2f")})

st.subheader("Monthly revenue for a category")
choice = st.selectbox("Category", view.category_key.tolist() or cat.category_key.tolist())
trend = cm[cm.category == choice].sort_values("year_month")
fig = go.Figure(go.Bar(x=trend.year_month, y=trend.revenue, marker_color=BLUE,
                       hovertemplate="%{x}<br>R$ %{y:,.0f}<extra></extra>"))
show(style(fig, 300).update_yaxes(tickprefix="R$ "))
