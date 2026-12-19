import plotly.graph_objects as go
import streamlit as st

from common import show, BLUE, GREY, ORANGE, THEMES, brl, insight, load, style

st.title("Delivery, reviews & sellers")
dr, tb, se = load("delay_reviews"), load("theme_by_star"), load("sellers")

insight("Logistics, not product, drives bad reviews. Orders that arrive on time or early average about "
        "4.2-4.4 stars; at 4+ days late the average falls to 2.6 or less and over half the reviews are 1-2 stars.")

left, right = st.columns(2)
with left:
    st.subheader("Review score vs days late")
    dr = dr.sort_values("delay_days")
    colors = [ORANGE if d > 0 else BLUE for d in dr.delay_days]
    fig = go.Figure(go.Bar(x=dr.delay_days, y=dr.avg_review, marker_color=colors, customdata=dr[["orders"]],
                           hovertemplate="%{x} days vs promise<br>avg %{y:.2f} stars<br>%{customdata[0]:,} orders"
                                         "<extra></extra>"))
    fig.update_xaxes(title="days delivered after (+) or before (-) the promised date")
    show(style(fig).update_yaxes(range=[1, 5]))
    st.caption("Delivered orders. Values beyond +/-20 days are grouped at the ends.")
with right:
    st.subheader("Complaint themes by star rating")
    stars = st.segmented_control("Star rating", [1, 2, 3, 4, 5], default=[1, 2], selection_mode="multi")
    sel = tb[tb.review_score.isin(stars or [1, 2, 3, 4, 5])]
    w = sel.reviews_with_text
    share = {label: (sel[col] * w).sum() / w.sum() for col, label in THEMES.items()}
    share = dict(sorted(share.items(), key=lambda kv: kv[1]))
    fig = go.Figure(go.Bar(y=list(share), x=list(share.values()), orientation="h", marker_color=BLUE,
                           text=[f"{v:.1%}" for v in share.values()], textposition="outside",
                           hovertemplate="%{y}: %{x:.1%} of reviews with text<extra></extra>"))
    show(style(fig, 330).update_xaxes(tickformat=".0%"))
    st.caption(f"{int(w.sum()):,} reviews with text; themes from a Portuguese keyword taxonomy (a review can "
               "mention several).")

st.subheader("Seller NLP scorecard")
st.caption("628 sellers with 30+ reviews. Primary issue = whether negative reviews mostly mention the product "
           "or the delivery.")
c1, c2, c3 = st.columns(3)
actions = c1.multiselect("Action", sorted(se.action.unique()),
                         default=[a for a in se.action.unique() if a != "OK"])
min_reviews = c2.slider("Minimum reviewed orders", 30, int(se.reviewed_orders.max()), 30, step=10)
states = c3.multiselect("Seller state", sorted(se.seller_state.unique()), placeholder="All")
view = se[se.reviewed_orders >= min_reviews]
if actions:
    view = view[view.action.isin(actions)]
if states:
    view = view[view.seller_state.isin(states)]
view = view.sort_values("pct_negative", ascending=False)

k = st.columns(4)
k[0].metric("Sellers shown", f"{len(view):,}")
k[1].metric("Product issues", f"{(view.primary_issue == 'product').sum():,}")
k[2].metric("Logistics issues", f"{(view.primary_issue == 'logistics').sum():,}")
k[3].metric("Their revenue", brl(view.revenue.sum()))

st.dataframe(
    view[["seller_id", "seller_city", "seller_state", "reviewed_orders", "avg_stars", "pct_negative", "pct_late",
          "primary_issue", "action", "revenue"]],
    hide_index=True, width="stretch", height=420,
    column_config={
        "seller_id": "Seller", "seller_city": "City", "seller_state": "State",
        "reviewed_orders": st.column_config.NumberColumn("Reviewed orders", format="%d"),
        "avg_stars": st.column_config.NumberColumn("Avg stars", format="%.2f"),
        "pct_negative": st.column_config.ProgressColumn("% negative", format="%.0f%%", min_value=0, max_value=100),
        "pct_late": st.column_config.ProgressColumn("% late", format="%.0f%%", min_value=0, max_value=100),
        "primary_issue": "Primary issue", "action": "Action",
        "revenue": st.column_config.NumberColumn("Revenue (R$)", format="%,.0f"),
    })
st.download_button("Download scorecard (CSV)", view.to_csv(index=False).encode(), "seller_scorecard.csv", "text/csv")

st.subheader("Where flagged sellers sit")
fig = go.Figure()
for issue, color in [("product", BLUE), ("logistics", ORANGE)]:
    d = se[(se.primary_issue == issue) & (se.action != "OK")]
    fig.add_trace(go.Scatter(x=d.pct_late, y=d.pct_negative, mode="markers", name=f"{issue} issue",
                             marker=dict(color=color, size=9, line=dict(color="white", width=1)),
                             customdata=d[["seller_id", "reviewed_orders"]],
                             hovertemplate="%{customdata[0]}<br>%{x:.0f}% late, %{y:.0f}% negative"
                                           "<br>%{customdata[1]} reviews<extra></extra>"))
ok = se[se.action == "OK"]
fig.add_trace(go.Scatter(x=ok.pct_late, y=ok.pct_negative, mode="markers", name="not flagged",
                         marker=dict(color=GREY, size=6, opacity=0.4), hoverinfo="skip"))
fig.update_xaxes(title="% of orders late", ticksuffix="%")
fig.update_yaxes(title="% negative reviews", ticksuffix="%")
show(style(fig, 420, legend=True))
