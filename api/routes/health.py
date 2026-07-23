"""GET /health — system status: GPU, DB connectivity, model load state."""

import subprocess
import sys
from pathlib import Path

from fastapi import APIRouter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from db import config
from api.schemas import HealthResponse
from api import state

router = APIRouter(tags=["system"])


def _gpu():
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.used,memory.total,utilization.gpu",
             "--format=csv,noheader,nounits"], text=True, timeout=5).strip()
        name, used, total, util = [x.strip() for x in out.split(",")]
        return {"name": name, "vram_used_mib": int(used), "vram_total_mib": int(total),
                "utilization_pct": int(util)}
    except Exception as e:
        return {"error": str(e)}


def _db_status():
    status = {}
    # PostgreSQL
    try:
        import psycopg2
        psycopg2.connect(**config.pg_dsn(), connect_timeout=3).close()
        status["postgresql"] = "up"
    except Exception:
        status["postgresql"] = "down"
    # MongoDB
    try:
        from pymongo import MongoClient
        MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=2000).admin.command("ping")
        status["mongodb"] = "up"
    except Exception:
        status["mongodb"] = "down"
    # Qdrant
    try:
        from qdrant_client import QdrantClient
        QdrantClient(host=config.QDRANT_HOST, port=config.QDRANT_PORT, timeout=3).get_collections()
        status["qdrant"] = "up"
    except Exception:
        status["qdrant"] = "down"
    # Neo4j
    try:
        from neo4j import GraphDatabase
        d = GraphDatabase.driver(config.NEO4J_URI, auth=config.NEO4J_AUTH)
        with d.session() as s:
            s.run("RETURN 1").single()
        d.close()
        status["neo4j"] = "up"
    except Exception:
        status["neo4j"] = "down"
    return status


@router.get("/health", response_model=HealthResponse)
def health():
    """Report GPU stats, database connectivity, and whether the model is loaded."""
    dbs = _db_status()
    overall = "ok" if all(v == "up" for v in dbs.values()) else "degraded"
    return HealthResponse(status=overall, model_loaded=state.MODEL_LOADED,
                          gpu=_gpu(), databases=dbs)
