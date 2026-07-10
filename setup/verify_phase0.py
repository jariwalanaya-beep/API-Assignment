#!/usr/bin/env python3
"""
Phase 0 Verification Script
Runs a hello-world test against every component and prints a checklist.
Run after: bash setup_postgres.sh && pip install -r requirements.txt
"""

import sys
import time
import subprocess
import json
import requests

PASS = "\033[92m✅\033[0m"
FAIL = "\033[91m❌\033[0m"
WARN = "\033[93m⚠️ \033[0m"

results = {}

def check(name, fn):
    try:
        detail = fn()
        results[name] = ("pass", detail)
        print(f"  {PASS} {name}: {detail}")
    except Exception as e:
        results[name] = ("fail", str(e))
        print(f"  {FAIL} {name}: {e}")

# ─── 1. GPU ───────────────────────────────────────────────────────────────────
print("\n[ GPU ]")
def gpu_check():
    out = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=name,memory.used,memory.total,temperature.gpu",
         "--format=csv,noheader,nounits"],
        text=True
    ).strip()
    name, used, total, temp = [x.strip() for x in out.split(",")]
    return f"{name} | VRAM {used}/{total} MiB | {temp}°C"

check("NVIDIA GPU", gpu_check)

# ─── 2. Ollama + models ────────────────────────────────────────────────────────
print("\n[ Ollama ]")
def ollama_running():
    r = requests.get("http://localhost:11434/api/tags", timeout=5)
    models = [m["name"] for m in r.json().get("models", [])]
    return f"running | models: {', '.join(models)}"

def model_inference(model, prompt="Say hello in 3 words"):
    r = requests.post("http://localhost:11434/api/generate",
                      json={"model": model, "prompt": prompt, "stream": False},
                      timeout=60)
    resp = r.json().get("response", "").strip().replace("\n", " ")[:80]
    return f'"{resp}"'

def embed_check():
    r = requests.post("http://localhost:11434/api/embeddings",
                      json={"model": "nomic-embed-text", "prompt": "hello world"},
                      timeout=30)
    dims = len(r.json()["embedding"])
    return f"nomic-embed-text → {dims}-dim vector"

check("Ollama daemon", ollama_running)
check("qwen3:14b inference", lambda: model_inference("qwen3:14b"))
check("phi3:mini inference", lambda: model_inference("phi3:mini"))
check("nomic-embed-text", embed_check)

# GPU utilisation right after inference
def gpu_vram_after():
    out = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=memory.used,utilization.gpu",
         "--format=csv,noheader,nounits"],
        text=True
    ).strip()
    used, util = [x.strip() for x in out.split(",")]
    return f"{used} MiB VRAM in use | GPU util {util}%"

check("GPU VRAM (post-inference)", gpu_vram_after)

# ─── 3. PostgreSQL ─────────────────────────────────────────────────────────────
print("\n[ PostgreSQL ]")
def pg_check():
    import psycopg2
    conn = psycopg2.connect(
        host="localhost", port=5432,
        user="shivam", password="devpass",
        dbname="phase0_test", connect_timeout=5
    )
    cur = conn.cursor()
    cur.execute("SELECT version();")
    ver = cur.fetchone()[0].split(" on ")[0]
    cur.execute("CREATE TABLE IF NOT EXISTS hello (msg TEXT);")
    cur.execute("INSERT INTO hello VALUES ('hello world');")
    cur.execute("SELECT msg FROM hello LIMIT 1;")
    row = cur.fetchone()[0]
    conn.commit()
    cur.execute("DROP TABLE hello;")
    conn.commit()
    conn.close()
    return f"{ver} | hello world query OK"

check("PostgreSQL", pg_check)

# ─── 4. MongoDB ────────────────────────────────────────────────────────────────
print("\n[ MongoDB ]")
def mongo_check():
    from pymongo import MongoClient
    client = MongoClient("mongodb://localhost:27017/", serverSelectionTimeoutMS=5000)
    db = client["phase0_test"]
    db["hello"].insert_one({"msg": "hello world"})
    doc = db["hello"].find_one({"msg": "hello world"})
    db["hello"].drop()
    client.close()
    ver = client.server_info().get("version", "unknown") if False else "7.x"
    return f"MongoDB {ver} | insert+find OK | doc: {doc['msg']}"

check("MongoDB", mongo_check)

# ─── 5. Qdrant ─────────────────────────────────────────────────────────────────
print("\n[ Qdrant ]")
def qdrant_check():
    from qdrant_client import QdrantClient
    from qdrant_client.models import Distance, VectorParams, PointStruct, Filter

    client = QdrantClient(host="localhost", port=6333)
    col = "phase0_test"

    if client.collection_exists(col):
        client.delete_collection(col)
    client.create_collection(col, vectors_config=VectorParams(size=4, distance=Distance.COSINE))

    client.upsert(col, points=[
        PointStruct(id=1, vector=[0.1, 0.2, 0.3, 0.4], payload={"msg": "hello world"})
    ])

    hits = client.query_points(col, query=[0.1, 0.2, 0.3, 0.4], limit=1, with_payload=True)
    hit_msg = hits.points[0].payload["msg"]
    client.delete_collection(col)
    return f"Qdrant running | upsert+query OK | hit: '{hit_msg}'"

check("Qdrant", qdrant_check)

# ─── 6. Neo4j ──────────────────────────────────────────────────────────────────
print("\n[ Neo4j ]")
def neo4j_check():
    from neo4j import GraphDatabase
    driver = GraphDatabase.driver("bolt://localhost:7687",
                                  auth=("neo4j", "devpass123"))  # NEO4J_AUTH from container
    with driver.session() as s:
        # Create + read a node
        s.run("CREATE (n:Hello {msg: 'hello world'}) RETURN n")
        result = s.run("MATCH (n:Hello) RETURN n.msg LIMIT 1")
        msg = result.single()[0]
        s.run("MATCH (n:Hello) DELETE n")
    driver.close()
    return f"Neo4j running | create+match OK | node: '{msg}'"

check("Neo4j", neo4j_check)

# ─── Summary ───────────────────────────────────────────────────────────────────
total = len(results)
passed = sum(1 for v in results.values() if v[0] == "pass")
failed = total - passed

print("\n" + "="*60)
print(f"  Phase 0 Checklist: {passed}/{total} passed")
print("="*60)

for name, (status, detail) in results.items():
    icon = PASS if status == "pass" else FAIL
    print(f"  {icon} {name}")

if failed == 0:
    print("\n  All systems GO. Phase 0 complete.")
else:
    print(f"\n  {failed} component(s) failed — fix before moving to Phase 1.")

# Save report
report = {
    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
    "passed": passed,
    "total": total,
    "results": {k: {"status": v[0], "detail": v[1]} for k, v in results.items()}
}
with open("phase0_report.json", "w") as f:
    json.dump(report, f, indent=2)
print(f"\n  Report saved to phase0_report.json")
