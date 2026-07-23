# Dashboard — Data Visualization

**Assignment:** Data Visualization  
**Phase:** 5

## Goal
A single-page web dashboard that shows everything in one view.

## Panels

| Panel | Chart Type | Data Source |
|-------|-----------|-------------|
| Sensitive data by type | Donut chart | ML classifier output |
| Risk level by database | Heatmap | Audit report (all 4 DBs) |
| Sensitive records over time | Line chart | Audit timeline |
| Data shape breakdown | Bar chart | train/val/test split |
| Live GPU stats | Gauge + sparkline | nvidia-smi |
| Access risk graph | Network graph | Neo4j `/risk-graph` |
| Recent flagged records | Table with badges | `/audit-report` API |

## Why this satisfies the DV assignment
- Multiple chart types (donut, heatmap, line, bar, network, gauge)
- Real data from the API (not hardcoded)
- Light/dark theme support
- Interactive: click a DB → drill into flagged records

## Stack
- **Streamlit** or **Dash** — dashboard framework
- **Plotly** — charts
- **Requests** — calls the FastAPI backend

## Status
✅ Complete — `dashboard/app.py` (Streamlit + Plotly). Every panel reads live
data from the API: KPI tiles, flagged-by-type / -database / -source bar charts,
GPU + DB health, the Neo4j access-risk breakdown, a flagged-records table, and
interactive **classify** + **RAG chat** tools. Colorblind-safe palette.

Run (API must be up): `../setup/venv/bin/python3 -m streamlit run dashboard/app.py`
