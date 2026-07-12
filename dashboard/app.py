"""
RegWatch dashboard — browse, filter, and search all tracked regulatory changes.

Run with:
    streamlit run dashboard/app.py
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

import streamlit as st
import pandas as pd
from dotenv import load_dotenv

from src.storage.database import get_all, init_db

load_dotenv()

st.set_page_config(page_title="RegWatch — Regulatory Change Monitor", layout="wide")

init_db()

st.title("📋 RegWatch — Regulatory Change Monitor")
st.caption(
    "AI-summarized regulatory bulletins across jurisdictions, "
    "classified by domain, affected business unit, and urgency."
)

records = get_all()

if not records:
    st.info(
        "No regulatory items in the database yet. Run `python src/main.py --demo` "
        "to populate it with sample data, or `python src/main.py` to fetch live feeds."
    )
    st.stop()

df = pd.DataFrame(records)

# --- Filters ---
col1, col2, col3, col4 = st.columns(4)
with col1:
    jurisdictions = ["All"] + sorted(df["jurisdiction"].unique().tolist())
    jurisdiction_filter = st.selectbox("Jurisdiction", jurisdictions)
with col2:
    domains = ["All"] + sorted(df["domain"].unique().tolist())
    domain_filter = st.selectbox("Domain", domains)
with col3:
    urgencies = ["All"] + ["Critical", "High", "Medium", "Low"]
    urgency_filter = st.selectbox("Urgency", urgencies)
with col4:
    search = st.text_input("Search title/summary", "")

filtered = df.copy()
if jurisdiction_filter != "All":
    filtered = filtered[filtered["jurisdiction"] == jurisdiction_filter]
if domain_filter != "All":
    filtered = filtered[filtered["domain"] == domain_filter]
if urgency_filter != "All":
    filtered = filtered[filtered["urgency"] == urgency_filter]
if search:
    mask = filtered["title"].str.contains(search, case=False, na=False) | filtered[
        "summary"
    ].str.contains(search, case=False, na=False)
    filtered = filtered[mask]

# --- Summary metrics ---
m1, m2, m3, m4 = st.columns(4)
m1.metric("Total tracked", len(df))
m2.metric("Critical", int((df["urgency"] == "Critical").sum()))
m3.metric("High", int((df["urgency"] == "High").sum()))
m4.metric("Jurisdictions", df["jurisdiction"].nunique())

st.divider()

urgency_color = {
    "Critical": "🔴",
    "High": "🟠",
    "Medium": "🟡",
    "Low": "🟢",
}

for _, row in filtered.iterrows():
    icon = urgency_color.get(row["urgency"], "⚪")
    with st.expander(f"{icon} [{row['urgency']}] {row['title']}"):
        c1, c2 = st.columns([3, 1])
        with c1:
            st.write(row["summary"])
            st.caption(
                f"**Domain:** {row['domain']}  |  **Jurisdiction:** {row['jurisdiction']}  "
                f"|  **Source:** {row['source_name']}"
            )
            if row.get("compliance_deadline"):
                st.warning(f"Compliance deadline: {row['compliance_deadline']}")
        with c2:
            st.write("**Affected units:**")
            for unit in str(row["business_units"]).split(","):
                if unit:
                    st.write(f"- {unit}")
            if row.get("link"):
                st.markdown(f"[Source link]({row['link']})")

st.divider()
st.caption(
    "⚠️ AI-generated summaries and urgency scores are a first-pass triage tool "
    "only and should be validated by qualified compliance/legal professionals."
)
