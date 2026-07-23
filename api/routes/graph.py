"""GET /risk-graph — who has access to which sensitive database (Neo4j)."""

import sys
from pathlib import Path

from fastapi import APIRouter, HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from db import config
from api.schemas import RiskGraphResponse

router = APIRouter(tags=["graph"])


@router.get("/risk-graph", response_model=RiskGraphResponse)
def risk_graph(limit: int = 200):
    """Return the employee→database access graph plus the highest-access employees."""
    try:
        from neo4j import GraphDatabase
        driver = GraphDatabase.driver(config.NEO4J_URI, auth=config.NEO4J_AUTH)
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Neo4j unavailable: {e}")

    nodes, edges = {}, []
    with driver.session() as s:
        # Employee -> Database access edges (the risk relationships)
        rows = s.run(
            """MATCH (e:Employee)-[:HAS_ACCESS_TO]->(d:Database)
               RETURN e.employee_id AS eid, e.name AS ename, d.name AS dname
               LIMIT $limit""", limit=limit).data()
        for r in rows:
            eid, did = f"emp:{r['eid']}", f"db:{r['dname']}"
            nodes[eid] = {"id": eid, "label": "Employee", "name": r["ename"]}
            nodes[did] = {"id": did, "label": "Database", "name": r["dname"]}
            edges.append({"source": eid, "target": did, "type": "HAS_ACCESS_TO"})

        # Employees with the most database access — the biggest risk concentration
        high = s.run(
            """MATCH (e:Employee)-[:HAS_ACCESS_TO]->(d:Database)
               RETURN e.name AS name, count(d) AS access_count,
                      collect(d.name) AS databases
               ORDER BY access_count DESC LIMIT 5""").data()
    driver.close()

    return RiskGraphResponse(
        nodes=list(nodes.values()), edges=edges, high_access_employees=high)
