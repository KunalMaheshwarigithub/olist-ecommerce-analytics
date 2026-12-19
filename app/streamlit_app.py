"""Olist e-commerce analytics: customer intelligence, demand forecasting and review NLP.
Run from the repo root:  streamlit run app/streamlit_app.py"""
import streamlit as st

st.set_page_config(page_title="Olist analytics", page_icon=":bar_chart:", layout="wide")

pages = [
    st.Page("views/overview.py", title="Overview", icon=":material/dashboard:", default=True),
    st.Page("views/customers.py", title="Customers & retention", icon=":material/group:"),
    st.Page("views/forecast.py", title="Demand forecast", icon=":material/trending_up:"),
    st.Page("views/reviews.py", title="Delivery, reviews & sellers", icon=":material/reviews:"),
    st.Page("views/inventory.py", title="Inventory (ABC-XYZ)", icon=":material/inventory_2:"),
]
nav = st.navigation(pages)

with st.sidebar:
    st.caption(
        "Olist Brazilian marketplace, orders Jan 2017 - Aug 2018 (99k orders, 96k customers). "
        "Models were trained in Kaggle notebooks; this app reads snapshots exported from the "
        "PostgreSQL BI layer (`src/export_app_data.py`)."
    )

nav.run()
