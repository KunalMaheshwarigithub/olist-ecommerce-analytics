"""Shared data loading, colours and chart styling for the Streamlit pages."""
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

DATA = Path(__file__).parent / "data"

BLUE, ORANGE, GREY, LIGHT_GREY, INK, MUTED = "#257de0", "#f47230", "#9c9c9c", "#d9d9d9", "#191919", "#5c5c5c"
BLUE_LIGHT, ORANGE_LIGHT = "rgba(37,125,224,0.15)", "rgba(244,114,48,0.18)"

THEMES = {"t_not_received": "Not received", "t_late": "Late delivery", "t_missing_partial": "Missing / partial",
          "t_wrong_item": "Wrong item", "t_damaged_defect": "Damaged / defect", "t_quality": "Quality",
          "t_service": "Service", "t_refund_return": "Refund / return"}


@st.cache_data
def load(name: str) -> pd.DataFrame:
    df = pd.read_parquet(DATA / f"{name}.parquet")
    if name == "forecast":
        df["forecast_date"] = pd.to_datetime(df["forecast_date"])
    return df


def brl(x: float, decimals: int = 0) -> str:
    """R$ with K/M suffix for big numbers (en-US grouping)."""
    if abs(x) >= 1e6:
        return f"R$ {x / 1e6:,.1f}M"
    if abs(x) >= 1e4:
        return f"R$ {x / 1e3:,.0f}K"
    return f"R$ {x:,.{decimals}f}"


def style(fig: go.Figure, height: int = 360, legend: bool = False) -> go.Figure:
    """One look for every chart: white background, recessive grid, no chart junk."""
    fig.update_layout(
        template="plotly_white", height=height, margin=dict(l=10, r=10, t=10, b=10),
        font=dict(family="Segoe UI, Arial, sans-serif", size=13, color=INK),
        showlegend=legend, hoverlabel=dict(bgcolor="white", font_size=13),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title=None),
    )
    fig.update_xaxes(showgrid=False, linecolor=LIGHT_GREY, title=None)
    fig.update_yaxes(gridcolor="#eeeeee", zeroline=False, title=None)
    # leave head-room so outside bar labels are never clipped
    for tr in fig.data:
        if tr.type == "bar" and tr.text is not None and tr.x is not None and len(tr.x):
            tr.cliponaxis = False
            if tr.orientation == "h":
                fig.update_xaxes(range=[0, max(tr.x) * 1.18])
            else:
                fig.update_yaxes(range=[0, max(tr.y) * 1.15])
    return fig


def show(fig: go.Figure) -> None:
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def insight(text: str) -> None:
    st.markdown(f"<div style='border-left:4px solid {BLUE};padding:6px 12px;margin:4px 0 16px 0;"
                f"background:#f3f7fd;border-radius:4px'><b style='color:{BLUE}'>Key insight</b>&nbsp; {text}</div>",
                unsafe_allow_html=True)
