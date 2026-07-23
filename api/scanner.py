"""
Database audit scanner — the engine behind GET /audit-report.

Walks the live PostgreSQL tables and MongoDB collections, serializes each record
to text, runs it through the ML classifier, and (for flagged records) extracts
the exact entities and a risk explanation. This is the "governance scan": real
databases in, a structured risk report out.

Records are sampled per source (default 25) so the endpoint stays responsive —
the point is a representative audit, not classifying every row synchronously.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from db import config
from ml.classifier import get_classifier
from nlp.entity_detector import detect_entities
from nlp.risk_explainer import explain

# Postgres tables worth scanning and how to render a row as text.
PG_TABLES = {
    "manager":  ["name", "email", "salary"],
    "employee": ["name", "email", "salary"],
    "customer": ["name", "email", "phone", "address"],
    "supplier": ["name", "email", "phone"],
    "payroll":  ["employee_id", "bank_account", "ifsc", "salary"],
    "product":  ["name", "category", "price"],
    "store":    ["name", "location"],
}
MONGO_COLLECTIONS = {
    "customer_feedback": "text",
    "hr_complaints": "body",
    "support_tickets": "message",
    "emails": "body",
    "audit_logs": "action",
}


def _row_to_text(table, cols, row):
    return f"{table}: " + ", ".join(f"{c}={row[c]}" for c in cols)


def _scan_postgres(sample_per_source):
    import psycopg2
    from psycopg2.extras import RealDictCursor
    conn = psycopg2.connect(**config.pg_dsn())
    cur = conn.cursor(cursor_factory=RealDictCursor)
    items = []
    for table, cols in PG_TABLES.items():
        cur.execute(f"SELECT {', '.join(cols)} FROM {table} "
                    f"ORDER BY random() LIMIT %s", (sample_per_source,))
        for row in cur.fetchall():
            items.append({"database": "PostgreSQL", "source": table,
                          "text": _row_to_text(table, cols, row)})
    conn.close()
    return items


def _scan_mongo(sample_per_source):
    from pymongo import MongoClient
    client = MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=5000)
    mdb = client[config.MONGO_DB]
    items = []
    for coll, field in MONGO_COLLECTIONS.items():
        for doc in mdb[coll].aggregate([{"$sample": {"size": sample_per_source}}]):
            text = str(doc.get(field, ""))
            if text:
                items.append({"database": "MongoDB", "source": coll, "text": text})
    client.close()
    return items


def run_audit(sample_per_source: int = 25, max_samples_returned: int = 40) -> dict:
    items = _scan_postgres(sample_per_source) + _scan_mongo(sample_per_source)
    clf = get_classifier()

    preds = clf.predict_batch([it["text"] for it in items])

    flagged = []
    by_type, by_source, by_db = {}, {}, {}
    for it, pred in zip(items, preds):
        if pred["label"] != 1:
            continue
        info = explain(it["text"], label=1, confidence=pred["confidence"])
        stype = info["primary_sensitivity_type"]
        if stype == "none":
            # Classifier flagged it but no regex entity matched — label it "other"
            # so the count still reflects the model's verdict.
            stype = "other"
        by_type[stype] = by_type.get(stype, 0) + 1
        by_source[it["source"]] = by_source.get(it["source"], 0) + 1
        by_db[it["database"]] = by_db.get(it["database"], 0) + 1
        flagged.append({
            "source": it["source"], "database": it["database"],
            "text": it["text"][:200], "confidence": pred["confidence"],
            "sensitivity_type": stype, "severity_level": info["severity_level"],
        })

    samples = _diverse_sample(flagged, max_samples_returned)
    return {
        "scanned": len(items),
        "flagged": len(flagged),
        "flagged_ratio": round(len(flagged) / len(items), 4) if items else 0.0,
        "by_sensitivity_type": by_type,
        "by_source": by_source,
        "by_database": by_db,
        "samples": samples,
    }


def _diverse_sample(flagged: list[dict], limit: int) -> list[dict]:
    """Return a representative, varied slice of the flagged records.

    Every record scores ~1.00 (the model is highly confident on this data), so
    sorting by confidence would just show one monotonous block of PostgreSQL PII
    rows. Instead we round-robin across (database, sensitivity_type) buckets so
    the table reflects the real mix — Postgres + Mongo, pii/financial/govt_id/
    credentials, medium/high/critical — which reads far more naturally.
    """
    import random
    from collections import defaultdict, deque

    buckets: dict = defaultdict(list)
    for r in flagged:
        buckets[(r["database"], r["sensitivity_type"])].append(r)
    for b in buckets.values():
        random.shuffle(b)  # vary which records surface each scan

    queues = [deque(b) for b in buckets.values()]
    random.shuffle(queues)
    out: list[dict] = []
    while queues and len(out) < limit:
        for q in queues:
            if q:
                out.append(q.popleft())
                if len(out) >= limit:
                    break
        queues = [q for q in queues if q]
    return out
