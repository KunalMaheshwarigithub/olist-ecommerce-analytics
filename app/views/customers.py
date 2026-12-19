import math

import plotly.graph_objects as go
import streamlit as st

from common import show, BLUE, GREY, brl, insight, load, style

st.title("Customers & retention")
cu = load("customers")

k = st.columns(5)
k[0].metric("Segmented customers", f"{len(cu):,}")
k[1].metric("Repeat customers", f"{cu.is_repeat.mean():.1%}")
k[2].metric("12-month CLV (calibrated)", brl(cu.clv_12m_calibrated.sum()))
k[3].metric("Avg 12-month CLV", brl(cu.clv_12m_calibrated.mean(), 2))
k[4].metric("Retention targets", f"{int(cu.retention_target.sum()):,}")

insight("97% of customers buy once, so retention is the lever, not acquisition. Loyal Repeaters are 2% of "
        "customers but are worth 3x the average 12-month CLV.")

tab_seg, tab_target = st.tabs(["Personas & RFM", "Retention targeting"])

with tab_seg:
    persona = cu.groupby("persona").agg(
        customers=("customer_unique_id", "size"), avg_spend=("lifetime_spend", "mean"),
        avg_clv=("clv_12m_calibrated", "mean"), repeat=("is_repeat", "mean"),
        avg_review=("avg_review", "mean"), late_share=("late_share", "mean"),
        revenue=("lifetime_spend", "sum")).sort_values("customers", ascending=False).reset_index()
    persona["share_customers"] = persona.customers / persona.customers.sum()
    persona["share_revenue"] = persona.revenue / persona.revenue.sum()
    st.subheader("K-Means personas")
    st.dataframe(
        persona[["persona", "customers", "share_customers", "share_revenue", "avg_spend", "avg_clv", "repeat",
                 "avg_review", "late_share"]],
        hide_index=True, width="stretch",
        column_config={
            "persona": "Persona", "customers": st.column_config.NumberColumn("Customers", format="%,d"),
            "share_customers": st.column_config.NumberColumn("% of customers", format="percent"),
            "share_revenue": st.column_config.NumberColumn("% of revenue", format="percent"),
            "avg_spend": st.column_config.NumberColumn("Avg lifetime spend", format="R$ %.2f"),
            "avg_clv": st.column_config.NumberColumn("Avg 12m CLV", format="R$ %.2f"),
            "repeat": st.column_config.NumberColumn("Repeat %", format="percent"),
            "avg_review": st.column_config.NumberColumn("Avg review", format="%.2f"),
            "late_share": st.column_config.NumberColumn("Share of orders late", format="percent"),
        })

    left, right = st.columns(2)
    rfm = cu.groupby("rfm_segment").agg(customers=("customer_unique_id", "size"),
                                        avg_clv=("clv_12m_calibrated", "mean")).reset_index()
    with left:
        st.subheader("Customers by RFM segment")
        fig = go.Figure(go.Bar(y=rfm.rfm_segment, x=rfm.customers, orientation="h", marker_color=BLUE,
                               text=rfm.customers.map("{:,}".format), textposition="outside",
                               hovertemplate="%{y}<br>%{x:,} customers<extra></extra>"))
        show(style(fig).update_yaxes(autorange="reversed"))
    with right:
        st.subheader("Average 12-month CLV by RFM segment")
        fig = go.Figure(go.Bar(y=rfm.rfm_segment, x=rfm.avg_clv, orientation="h", marker_color=BLUE,
                               text=rfm.avg_clv.map("R$ {:.2f}".format), textposition="outside",
                               hovertemplate="%{y}<br>R$ %{x:.2f}<extra></extra>"))
        show(style(fig).update_yaxes(autorange="reversed"))

with tab_target:
    scored = cu.dropna(subset=["repeat_score"]).sort_values("repeat_score", ascending=False)
    st.markdown(
        f"The repeat-purchase model (logistic regression) scores the **{len(scored):,} customers whose first "
        "purchase was Mar-Aug 2018** on their chance of a second purchase within 180 days. On the holdout it "
        "reached AUC 0.58 and **1.7x lift in the top decile** (about 2% of buyers repeat), so it ranks customers "
        "for a campaign rather than predicting who will certainly return.")
    c1, c2, c3 = st.columns([2, 2, 2])
    top_pct = c1.slider("Target the top % by repeat score", 5, 50, 10, step=5)
    states = c2.multiselect("Customer state", sorted(scored.customer_state.dropna().unique()), placeholder="All")
    personas = c3.multiselect("Persona", sorted(scored.persona.unique()), placeholder="All")

    targets = scored.head(math.ceil(len(scored) * top_pct / 100))
    if states:
        targets = targets[targets.customer_state.isin(states)]
    if personas:
        targets = targets[targets.persona.isin(personas)]

    k = st.columns(4)
    k[0].metric("Customers targeted", f"{len(targets):,}")
    k[1].metric("Their 12-month CLV", brl(targets.clv_12m_calibrated.sum()))
    k[2].metric("Avg CLV per target", brl(targets.clv_12m_calibrated.mean() if len(targets) else 0, 2))
    k[3].metric("Min score in list", f"{targets.repeat_score.min():.3f}" if len(targets) else "-")

    left, right = st.columns(2)
    with left:
        st.subheader("Targets by state (top 10)")
        by_state = targets.customer_state.value_counts().head(10)
        fig = go.Figure(go.Bar(y=by_state.index, x=by_state.values, orientation="h", marker_color=BLUE,
                               text=by_state.values, textposition="outside",
                               hovertemplate="%{y}<br>%{x:,} customers<extra></extra>"))
        show(style(fig, 320).update_yaxes(autorange="reversed"))
    with right:
        st.subheader("Targets by persona")
        by_p = targets.persona.value_counts()
        fig = go.Figure(go.Bar(y=by_p.index, x=by_p.values, orientation="h", marker_color=GREY,
                               text=by_p.values, textposition="outside",
                               hovertemplate="%{y}<br>%{x:,} customers<extra></extra>"))
        show(style(fig, 320).update_yaxes(autorange="reversed"))

    cols = ["customer_unique_id", "customer_state", "persona", "rfm_segment", "repeat_score", "clv_12m_calibrated"]
    st.download_button("Download target list (CSV)", targets[cols].to_csv(index=False).encode(),
                       file_name=f"retention_targets_top{top_pct}.csv", mime="text/csv", type="primary")
    st.dataframe(targets[cols].head(200), hide_index=True, width="stretch",
                 column_config={"customer_unique_id": "Customer", "customer_state": "State", "persona": "Persona",
                                "rfm_segment": "RFM segment",
                                "repeat_score": st.column_config.NumberColumn("Repeat score", format="%.3f"),
                                "clv_12m_calibrated": st.column_config.NumberColumn("12m CLV", format="R$ %.2f")})
    st.caption("Showing the first 200 rows; the CSV holds the full list.")
