import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from common import show, BLUE, ORANGE, ORANGE_LIGHT, insight, load, style

st.title("Demand forecast & capacity")
fc = load("forecast")
future = fc[fc.actual_orders.isna()]
bf = future[future.forecast_date == "2018-11-23"].iloc[0]

k = st.columns(4)
k[0].metric("Black Friday 2018 (23 Nov)", f"{bf.forecast_orders:,.0f} orders",
            help=f"80% interval {bf.yhat_lower:,.0f} - {bf.yhat_upper:,.0f}")
k[1].metric("November 2018 forecast", f"{future[future.forecast_date.dt.month == 11].forecast_orders.sum():,.0f}")
k[2].metric("November 2017 actual", f"{fc[(fc.forecast_date >= '2017-11-01') & (fc.forecast_date <= '2017-11-30')].actual_orders.sum():,.0f}")
k[3].metric("Model holdout WAPE", "17.6%", help="Prophet v2 on an 8-week holdout; seasonal-naive baseline 23.4%")

normal_day = future[future.forecast_date.dt.month.isin([9, 10])].forecast_orders.median()
insight(f"Black Friday 2018 is forecast at about {bf.forecast_orders:,.0f} orders in one day, roughly "
        f"{bf.forecast_orders / normal_day:.0f}x a normal Sep-Oct day. Plan capacity for the top of the 80% interval "
        f"({bf.yhat_lower:,.0f}-{bf.yhat_upper:,.0f}), not the point forecast. A SARIMA model forecast far lower "
        "(about 790), so treat this as a scenario, not a certainty.")

c1, c2 = st.columns([3, 1])
start, end = c1.select_slider(
    "Date range", options=list(fc.forecast_date.dt.date),
    value=(pd.Timestamp("2018-01-01").date(), fc.forecast_date.max().date()))
capacity = c2.number_input("Daily fulfilment capacity (orders)", min_value=100, max_value=3000, value=600, step=50)

view = fc[(fc.forecast_date.dt.date >= start) & (fc.forecast_date.dt.date <= end)]
fig = go.Figure([
    go.Scatter(x=view.forecast_date, y=view.yhat_upper, line=dict(width=0), hoverinfo="skip", showlegend=False),
    go.Scatter(x=view.forecast_date, y=view.yhat_lower, line=dict(width=0), fill="tonexty", fillcolor=ORANGE_LIGHT,
               name="80% interval", hoverinfo="skip"),
    go.Scatter(x=view.forecast_date, y=view.actual_orders, name="Actual", line=dict(color=BLUE, width=2),
               hovertemplate="%{x|%d %b %Y}<br>Actual %{y:,.0f}<extra></extra>"),
    go.Scatter(x=view.forecast_date, y=view.forecast_orders.where(view.actual_orders.isna()), name="Prophet forecast",
               line=dict(color=ORANGE, width=2),
               hovertemplate="%{x|%d %b %Y}<br>Forecast %{y:,.0f}<extra></extra>"),
])
fig.add_hline(y=capacity, line=dict(color="#191919", width=1, dash="dash"),
              annotation_text=f"capacity {capacity:,}", annotation_position="top left")
show(style(fig, 420, legend=True).update_layout(hovermode="x unified"))

st.subheader("Capacity check for the forecast period")
risk = future.assign(
    status=lambda d: pd.cut(d.yhat_upper - capacity, [-1e9, 0, d.yhat_upper.max()],
                            labels=["OK", "Upper bound above capacity"]).astype(str))
risk.loc[risk.forecast_orders > capacity, "status"] = "Forecast above capacity"
at_risk = risk[risk.status != "OK"]
if at_risk.empty:
    st.success(f"No forecast day exceeds {capacity:,} orders, even at the top of the 80% interval.")
else:
    st.warning(f"{len(at_risk)} day(s) may exceed {capacity:,} orders. Add temporary capacity or carrier slots.")
    st.dataframe(at_risk[["forecast_date", "forecast_orders", "yhat_lower", "yhat_upper", "status"]],
                 hide_index=True, width="stretch",
                 column_config={"forecast_date": st.column_config.DateColumn("Date", format="ddd D MMM YYYY"),
                                "forecast_orders": st.column_config.NumberColumn("Forecast", format="%,.0f"),
                                "yhat_lower": st.column_config.NumberColumn("Low (80%)", format="%,.0f"),
                                "yhat_upper": st.column_config.NumberColumn("High (80%)", format="%,.0f"),
                                "status": "Status"})

monthly = (future.assign(month=future.forecast_date.dt.strftime("%Y-%m")).groupby("month")
           .agg(days=("forecast_date", "size"), forecast=("forecast_orders", "sum"),
                peak_day=("forecast_orders", "max")).reset_index())
st.subheader("Forecast by month")
st.dataframe(monthly, hide_index=True, width="stretch",
             column_config={"month": "Month", "days": "Days forecast",
                            "forecast": st.column_config.NumberColumn("Forecast orders", format="%,.0f"),
                            "peak_day": st.column_config.NumberColumn("Busiest day", format="%,.0f")})
first = future.forecast_date.min()
st.caption(f"{first:%B %Y} is partial: the forecast starts on {first:%d %b}, the day after the last actual order.")
