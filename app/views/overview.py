import plotly.graph_objects as go
import streamlit as st

from common import show, BLUE, ORANGE, brl, insight, load, style

st.title("Executive overview")
sm = load("state_month")

# filters: one row above the charts
c1, c2 = st.columns([1, 3])
year = c1.segmented_control("Year", ["All", "2017", "2018"], default="All")
states = c2.multiselect("Customer state", sorted(sm.customer_state.dropna().unique()), placeholder="All states")
df = sm.copy()
if year and year != "All":
    df = df[df.year_month.str.startswith(year)]
if states:
    df = df[df.customer_state.isin(states)]

if df.empty:
    st.info("No orders for this selection.")
    st.stop()

rev, orders = df.revenue.sum(), df.orders.sum()
k = st.columns(6)
k[0].metric("Revenue", brl(rev))
k[1].metric("Orders", f"{orders:,.0f}")
k[2].metric("Average order value", brl(rev / orders, 2))
k[3].metric("Avg review score", f"{df.review_sum.sum() / df.reviews.sum():.2f}")
k[4].metric("Late deliveries", f"{df.late.sum() / df.delivered.sum():.1%}")
k[5].metric("Avg delivery days", f"{df.delivery_days_sum.sum() / df.delivered.sum():.1f}")

insight("Revenue climbed through 2017, peaked at Black Friday (Nov 2017) and has plateaued near R$ 1M a month "
        "in 2018. São Paulo alone brings 37% of revenue, and 97% of customers never come back.")

month = df.groupby("year_month", as_index=False).agg(revenue=("revenue", "sum"), orders=("orders", "sum"),
                                                     late=("late", "sum"), delivered=("delivered", "sum"))
month["late_pct"] = month.late / month.delivered

left, right = st.columns(2)
with left:
    st.subheader("Monthly revenue")
    fig = go.Figure(go.Scatter(x=month.year_month, y=month.revenue, mode="lines+markers",
                               line=dict(color=BLUE, width=2), marker=dict(size=8),
                               hovertemplate="%{x}<br>R$ %{y:,.0f}<extra></extra>"))
    show(style(fig).update_yaxes(tickprefix="R$ "))
with right:
    st.subheader("Late delivery rate by month")
    fig = go.Figure(go.Bar(x=month.year_month, y=month.late_pct, marker_color=ORANGE,
                           hovertemplate="%{x}<br>%{y:.1%} late<extra></extra>"))
    show(style(fig).update_yaxes(tickformat=".0%"))

st.subheader("Customer states")
state = df.groupby("customer_state", as_index=False).agg(
    revenue=("revenue", "sum"), orders=("orders", "sum"), late=("late", "sum"), delivered=("delivered", "sum"),
    review_sum=("review_sum", "sum"), reviews=("reviews", "sum"), dsum=("delivery_days_sum", "sum"))
state["revenue_share"] = state.revenue / state.revenue.sum()
state["late_pct"] = state.late / state.delivered
state["avg_review"] = state.review_sum / state.reviews
state["avg_delivery_days"] = state.dsum / state.delivered
state = state.sort_values("revenue", ascending=False)
st.dataframe(
    state[["customer_state", "revenue", "revenue_share", "orders", "avg_delivery_days", "late_pct", "avg_review"]],
    hide_index=True, width="stretch",
    column_config={
        "customer_state": "State",
        "revenue": st.column_config.NumberColumn("Revenue (R$)", format="%,.0f"),
        "revenue_share": st.column_config.ProgressColumn("Share of revenue", format="percent", min_value=0,
                                                         max_value=float(state.revenue_share.max())),
        "orders": st.column_config.NumberColumn("Orders", format="%,d"),
        "avg_delivery_days": st.column_config.NumberColumn("Avg delivery days", format="%.1f"),
        "late_pct": st.column_config.NumberColumn("Late %", format="percent"),
        "avg_review": st.column_config.NumberColumn("Avg review", format="%.2f"),
    })
