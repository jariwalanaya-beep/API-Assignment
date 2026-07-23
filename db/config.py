#!/usr/bin/env python3
"""
Shared database configuration — single source of truth for connection settings.
Both the seeder (dataset/../db/seed.py) and the API (api/) import from here so
there is exactly one place that knows how to reach each database.

All values can be overridden with environment variables, but the defaults match
the local dev setup from setup/verify_phase0.py and the Docker containers.
"""

import os

# ─── PostgreSQL (structured / transactional) ──────────────────────────────────
POSTGRES = {
    "host": os.getenv("PG_HOST", "localhost"),
    "port": int(os.getenv("PG_PORT", "5432")),
    "user": os.getenv("PG_USER", "shivam"),
    "password": os.getenv("PG_PASSWORD", "devpass"),
    "dbname": os.getenv("PG_DBNAME", "supermarket_governance"),
}
# The bootstrap DB we connect to in order to CREATE the app database if missing.
POSTGRES_BOOTSTRAP_DB = os.getenv("PG_BOOTSTRAP_DB", "postgres")

# ─── MongoDB (semi-structured documents) ──────────────────────────────────────
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
MONGO_DB = os.getenv("MONGO_DB", "supermarket_governance")

# ─── Qdrant (vector store for policy documents) ───────────────────────────────
QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
QDRANT_COLLECTION = os.getenv("QDRANT_COLLECTION", "policy_documents")
EMBED_DIM = 768  # nomic-embed-text output dimension

# ─── Neo4j (graph / access relationships) ─────────────────────────────────────
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_AUTH = (os.getenv("NEO4J_USER", "neo4j"), os.getenv("NEO4J_PASSWORD", "devpass123"))

# ─── Ollama (local models: embeddings + generation) ───────────────────────────
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")
GEN_MODEL = os.getenv("GEN_MODEL", "qwen3:14b")
# Seconds Ollama keeps a model in VRAM after a request. 0 = unload immediately,
# so the embed model and qwen3 never coexist with the resident 4-bit classifier
# on a 12GB GPU. Raise it if you have more VRAM and want lower latency.
OLLAMA_KEEP_ALIVE = int(os.getenv("OLLAMA_KEEP_ALIVE", "0"))


def pg_dsn(dbname=None):
    """Return a psycopg2-style connection kwargs dict for the given database."""
    cfg = dict(POSTGRES)
    if dbname:
        cfg["dbname"] = dbname
    return cfg
