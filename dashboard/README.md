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
🔲 Coming in Phase 5
