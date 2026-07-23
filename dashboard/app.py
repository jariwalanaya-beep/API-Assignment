#!/usr/bin/env python3
"""
Data Visualization dashboard (Phase 5) — one page over the live API.

Every panel is real data pulled from the FastAPI backend (no hardcoding):
  KPIs + risk breakdowns ← GET /audit-report
  GPU + DB status        ← GET /health
  access-risk graph      ← GET /risk-graph
  interactive classify   ← POST /classify
  policy Q&A (RAG)       ← POST /chat-doc

Run (API must be up on :8000):
    ../setup/venv/bin/python3 -m streamlit run dashboard/app.py
"""

import requests
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

API = "http://127.0.0.1:8000"

# Okabe-Ito colorblind-safe categorical palette, assigned in fixed order per type.
TYPE_COLORS = {
    "pii":         "#0072B2",  # blue
    "financial":   "#E69F00",  # orange
    "credentials": "#D55E00",  # vermillion
    "hr_medical":  "#009E73",  # green
    "govt_id":     "#CC79A7",  # purple
    "other":       "#999999",  # gray
}
INK = "#1a1a1a"
GRID = "rgba(130,130,130,0.25)"

st.set_page_config(page_title="AI Data Governance", page_icon="🛡️", layout="wide")


# ─── Data helpers ─────────────────────────────────────────────────────────────
@st.cache_data(ttl=30)
def get(path, **params):
    r = requests.get(f"{API}{path}", params=params, timeout=120)
    r.raise_for_status()
    return r.json()

def post(path, payload):
    r = requests.post(f"{API}{path}", json=payload, timeout=180)
    r.raise_for_status()
    return r.json()

def bar(counts: dict, title: str, color_map=None, single="#0072B2"):
    counts = dict(sorted(counts.items(), key=lambda kv: kv[1], reverse=True))
    keys = list(counts)
    colors = [color_map.get(k, single) for k in keys] if color_map else single
    fig = go.Figure(go.Bar(
        x=list(counts.values()), y=keys, orientation="h",
        marker_color=colors, marker_line_width=0,
        text=list(counts.values()), textposition="outside",
        hovertemplate="%{y}: %{x}<extra></extra>",
    ))
    fig.update_layout(
        title=title, height=max(180, 60 + 34 * len(keys)),
        margin=dict(l=10, r=30, t=48, b=10), plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)", yaxis=dict(autorange="reversed"),
        xaxis=dict(showgrid=True, gridcolor=GRID, zeroline=False),
        font=dict(size=13),
    )
    return fig


# ─── Header + health ──────────────────────────────────────────────────────────
st.title("🛡️ AI Data Governance Platform")
st.caption("Live sensitive-data scan across PostgreSQL · MongoDB · Qdrant · Neo4j")

try:
    health = get("/health")
except Exception as e:
    st.error(f"API not reachable at {API} — start it with `uvicorn api.main:app`.\n\n{e}")
    st.stop()

hc = st.columns(6)
hc[0].metric("API", health["status"].upper())
hc[1].metric("Model", "loaded" if health["model_loaded"] else "off")
gpu = health.get("gpu", {})
if "vram_used_mib" in gpu:
    hc[2].metric("GPU VRAM", f"{gpu['vram_used_mib']}/{gpu['vram_total_mib']} MiB")
    hc[3].metric("GPU util", f"{gpu.get('utilization_pct', 0)}%")
up = sum(1 for v in health["databases"].values() if v == "up")
hc[4].metric("Databases up", f"{up}/4")
hc[5].metric("DBs", "  ".join("🟢" if v == "up" else "🔴" for v in health["databases"].values()))

st.divider()

# ─── Audit report (main risk panels) ──────────────────────────────────────────
left, right = st.columns([1, 1])
with left:
    sample = st.slider("Records sampled per table/collection", 5, 100, 25, step=5)
with right:
    st.write("")
    if st.button("🔄 Re-run scan", use_container_width=True):
        st.cache_data.clear()

with st.spinner("Scanning live databases through the ML classifier…"):
    audit = get("/audit-report", sample_per_source=sample)

k = st.columns(4)
k[0].metric("Records scanned", audit["scanned"])
k[1].metric("Flagged sensitive", audit["flagged"])
k[2].metric("Flagged ratio", f"{audit['flagged_ratio']*100:.1f}%")
k[3].metric("Sensitivity types", len(audit["by_sensitivity_type"]))

c1, c2 = st.columns(2)
if audit["by_sensitivity_type"]:
    c1.plotly_chart(bar(audit["by_sensitivity_type"], "Flagged by sensitivity type",
                        color_map=TYPE_COLORS), use_container_width=True)
if audit["by_database"]:
    c2.plotly_chart(bar(audit["by_database"], "Flagged by database", single="#56B4E9"),
                    use_container_width=True)
if audit["by_source"]:
    st.plotly_chart(bar(audit["by_source"], "Flagged by source (table / collection)",
                       single="#009E73"), use_container_width=True)

st.subheader("🚩 Flagged records (highest confidence)")
if audit["samples"]:
    df = pd.DataFrame(audit["samples"])[
        ["database", "source", "sensitivity_type", "severity_level", "confidence", "text"]]
    st.dataframe(df, use_container_width=True, hide_index=True,
                 column_config={"confidence": st.column_config.ProgressColumn(
                     "confidence", min_value=0.0, max_value=1.0, format="%.2f")})

st.divider()

# ─── Access-risk graph (Neo4j) ────────────────────────────────────────────────
st.subheader("🔗 Access-risk: employees with the most database access")
try:
    graph = get("/risk-graph")
    if graph["high_access_employees"]:
        gdf = pd.DataFrame(graph["high_access_employees"])
        gdf["databases"] = gdf["databases"].apply(lambda ds: ", ".join(ds))
        gc1, gc2 = st.columns([1, 1])
        gc1.plotly_chart(bar({r["name"]: r["access_count"] for r in graph["high_access_employees"]},
                             "Databases accessible per employee", single="#CC79A7"),
                         use_container_width=True)
        gc2.dataframe(gdf, use_container_width=True, hide_index=True)
        st.caption(f"Graph: {len(graph['nodes'])} nodes · {len(graph['edges'])} access edges")
except Exception as e:
    st.info(f"Risk graph unavailable: {e}")

st.divider()

# ─── Interactive tools ────────────────────────────────────────────────────────
t1, t2 = st.columns(2)
with t1:
    st.subheader("🔍 Classify text")
    text = st.text_area("Paste a record or snippet",
                        "employee salary 85000 bank_account 9876543210 ifsc HDFC0001234",
                        height=90)
    if st.button("Classify", use_container_width=True):
        res = post("/classify", {"text": text})
        color = "#D55E00" if res["label"] == 1 else "#009E73"
        st.markdown(f"### :{'red' if res['label']==1 else 'green'}[{res['label_name'].upper()}]  "
                    f"({res['confidence']*100:.1f}%)")
        st.write(f"**Severity:** {res['severity_level']}  ·  "
                 f"**Type:** {res['primary_sensitivity_type']}")
        st.write(res["explanation"])
        if res["entities"]:
            st.table(pd.DataFrame(res["entities"]))

with t2:
    st.subheader("💬 Ask the policy docs (RAG)")
    q = st.text_input("Question", "What data is considered sensitive?")
    if st.button("Ask", use_container_width=True):
        with st.spinner("Retrieving policy chunks and generating…"):
            res = post("/chat-doc", {"question": q, "top_k": 3})
        st.write(res["answer"])
        st.caption("Citations: " + ", ".join(res["citations"]))
        with st.expander("Retrieved chunks"):
            for c in res["sources"]:
                st.write(f"**[{c['score']}] {c['document']}** — {c['text']}")
