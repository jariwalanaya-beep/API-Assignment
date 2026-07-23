#!/usr/bin/env python3
"""
Seed all 4 databases with a coherent synthetic supermarket dataset.

This is what makes /audit-report a *real* scan: the API walks live databases
that actually contain a realistic mix of safe and sensitive records, instead of
reading a flat file. One set of entities is generated in Python first, then
loaded into every store so relationships line up across databases — the same
employee that owns a Postgres payroll row is the node the Neo4j access graph
grants database access to.

Sensitive fields (what the ML classifier is trained to catch) are marked in the
SENSITIVE_FIELDS map below and are what the audit scanner flags.

Usage:
    ../setup/venv/bin/python3 -m db.seed          # from repo root:  python3 -m db.seed
    python3 db/seed.py --only postgres,mongo      # seed a subset

Idempotent: each store is dropped/recreated on every run.
"""

import argparse
import json
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

import requests
from faker import Faker

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from db import config

fake = Faker("en_IN")
Faker.seed(7)
random.seed(7)

# ─── Domain constants (kept in sync with dataset/generate_dataset.py) ──────────
STORES = ["FreshMart Andheri", "QuickSave Pune", "DailyNeeds Bengaluru",
          "MegaStore Chennai", "ValueMart Hyderabad", "FreshCart Delhi"]
CITIES = ["Mumbai", "Pune", "Bengaluru", "Chennai", "Hyderabad", "Delhi"]
PRODUCTS = ["Amul Butter 500g", "Tata Salt 1kg", "Aashirvaad Atta 5kg",
            "Nestle KitKat", "Britannia Bread", "Maggi Noodles", "Surf Excel 3kg",
            "Colgate MaxFresh", "Lays Classic 90g", "Parle-G Biscuits",
            "Pepsi 2L", "Fortune Rice 5kg", "MDH Masala", "Haldiram Namkeen"]
CATEGORIES = ["Dairy", "Staples", "Snacks", "Beverages", "Personal Care",
              "Household", "Ready to Eat", "Spices"]

# Which columns hold sensitive data, by table — the audit scanner uses this to
# know which fields to flag and what sensitivity type to assign.
SENSITIVE_FIELDS = {
    "manager":  {"email": "pii", "salary": "financial"},
    "employee": {"email": "pii", "salary": "financial"},
    "customer": {"email": "pii", "phone": "pii", "address": "pii"},
    "supplier": {"email": "pii", "phone": "pii"},
    "payroll":  {"bank_account": "financial", "ifsc": "financial", "salary": "financial"},
}


# ─── Helpers ──────────────────────────────────────────────────────────────────
def pan():
    L = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    return "".join(random.choice(L) for _ in range(5)) + str(random.randint(1000, 9999)) + random.choice(L)

def aadhaar():
    return f"{random.randint(2,9)}" + "".join(str(random.randint(0, 9)) for _ in range(11))

def ifsc():
    return random.choice(["HDFC", "ICIC", "SBIN", "AXIS", "KOTK", "PUNB"]) + "0" + \
        "".join(str(random.randint(0, 9)) for _ in range(6))

def bank_account():
    return "".join(str(random.randint(0, 9)) for _ in range(random.choice([11, 12, 14])))

def salary():
    return random.choice([random.randint(18000, 45000), random.randint(50000, 120000),
                          random.randint(130000, 500000)])

def api_key():
    return random.choice([
        "sk-" + fake.sha256()[:40], "ghp_" + fake.sha256()[:36],
        "AKIA" + "".join(random.choices("ABCDEFGHIJKLMNOPQRSTUVWXYZ234567", k=16)),
    ])


# ─── Entity generation (shared across all databases) ──────────────────────────
def build_entities():
    """Generate one internally-consistent world used by every database."""
    stores, managers, employees, customers, products, suppliers = [], [], [], [], [], []

    for i, (sname, city) in enumerate(zip(STORES, CITIES), start=1):
        stores.append({"store_id": i, "name": sname, "location": city, "manager_id": i})

    for i in range(1, len(STORES) + 1):
        managers.append({"manager_id": i, "name": fake.name(),
                         "email": fake.email(), "salary": salary(), "store_id": i})

    eid = 1
    for store in stores:
        for _ in range(random.randint(5, 8)):
            employees.append({
                "employee_id": eid, "name": fake.name(), "email": fake.email(),
                "salary": salary(), "manager_id": store["manager_id"],
                "store_id": store["store_id"],
            })
            eid += 1

    for i in range(1, 121):
        customers.append({"customer_id": i, "name": fake.name(), "email": fake.email(),
                          "phone": fake.phone_number(), "address": fake.address().replace("\n", ", ")})

    for i, pname in enumerate(PRODUCTS, start=1):
        products.append({"product_id": i, "name": pname, "category": random.choice(CATEGORIES),
                        "price": round(random.uniform(20, 999), 2)})

    for i in range(1, 9):
        suppliers.append({"supplier_id": i, "name": fake.company(),
                         "email": fake.company_email(), "phone": fake.phone_number()})

    inventory = []
    inv_id = 1
    for p in products:
        for s in random.sample(stores, k=random.randint(3, len(stores))):
            inventory.append({"inventory_id": inv_id, "product_id": p["product_id"],
                             "store_id": s["store_id"], "quantity": random.randint(0, 500)})
            inv_id += 1

    sales = []
    for i in range(1, 251):
        cust = random.choice(customers)
        store = random.choice(stores)
        days_ago = random.randint(0, 180)
        sales.append({"sale_id": i, "customer_id": cust["customer_id"], "store_id": store["store_id"],
                     "total": round(random.uniform(50, 5000), 2),
                     "date": (datetime.now() - timedelta(days=days_ago)).strftime("%Y-%m-%d")})

    payroll = []
    for i, emp in enumerate(employees, start=1):
        payroll.append({"payroll_id": i, "employee_id": emp["employee_id"],
                       "bank_account": bank_account(), "ifsc": ifsc(), "salary": emp["salary"]})

    return dict(stores=stores, managers=managers, employees=employees, customers=customers,
                products=products, suppliers=suppliers, inventory=inventory,
                sales=sales, payroll=payroll)


# ─── PostgreSQL ───────────────────────────────────────────────────────────────
PG_SCHEMA = """
DROP TABLE IF EXISTS payroll, sales, inventory, supplier, product, customer,
                     employee, manager, store CASCADE;

CREATE TABLE store    (store_id INT PRIMARY KEY, name TEXT, location TEXT, manager_id INT);
CREATE TABLE manager  (manager_id INT PRIMARY KEY, name TEXT, email TEXT, salary INT, store_id INT);
CREATE TABLE employee (employee_id INT PRIMARY KEY, name TEXT, email TEXT, salary INT,
                       manager_id INT, store_id INT);
CREATE TABLE customer (customer_id INT PRIMARY KEY, name TEXT, email TEXT, phone TEXT, address TEXT);
CREATE TABLE product  (product_id INT PRIMARY KEY, name TEXT, category TEXT, price NUMERIC);
CREATE TABLE supplier (supplier_id INT PRIMARY KEY, name TEXT, email TEXT, phone TEXT);
CREATE TABLE inventory(inventory_id INT PRIMARY KEY, product_id INT, store_id INT, quantity INT);
CREATE TABLE sales    (sale_id INT PRIMARY KEY, customer_id INT, store_id INT, total NUMERIC, date DATE);
CREATE TABLE payroll  (payroll_id INT PRIMARY KEY, employee_id INT, bank_account TEXT, ifsc TEXT, salary INT);
"""

def ensure_pg_database():
    """Create the app database if it doesn't exist (connect to bootstrap db first)."""
    import psycopg2
    from psycopg2 import sql
    conn = psycopg2.connect(**config.pg_dsn(config.POSTGRES_BOOTSTRAP_DB))
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM pg_database WHERE datname = %s;", (config.POSTGRES["dbname"],))
    if not cur.fetchone():
        cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(config.POSTGRES["dbname"])))
    conn.close()

def seed_postgres(e):
    import psycopg2
    from psycopg2.extras import execute_values
    ensure_pg_database()
    conn = psycopg2.connect(**config.pg_dsn())
    cur = conn.cursor()
    cur.execute(PG_SCHEMA)

    def bulk(table, cols, rows):
        execute_values(cur,
            f"INSERT INTO {table} ({', '.join(cols)}) VALUES %s",
            [tuple(r[c] for c in cols) for r in rows])

    bulk("store",    ["store_id", "name", "location", "manager_id"], e["stores"])
    bulk("manager",  ["manager_id", "name", "email", "salary", "store_id"], e["managers"])
    bulk("employee", ["employee_id", "name", "email", "salary", "manager_id", "store_id"], e["employees"])
    bulk("customer", ["customer_id", "name", "email", "phone", "address"], e["customers"])
    bulk("product",  ["product_id", "name", "category", "price"], e["products"])
    bulk("supplier", ["supplier_id", "name", "email", "phone"], e["suppliers"])
    bulk("inventory",["inventory_id", "product_id", "store_id", "quantity"], e["inventory"])
    bulk("sales",    ["sale_id", "customer_id", "store_id", "total", "date"], e["sales"])
    bulk("payroll",  ["payroll_id", "employee_id", "bank_account", "ifsc", "salary"], e["payroll"])

    conn.commit()
    cur.execute("SELECT count(*) FROM customer;")
    n = cur.fetchone()[0]
    conn.close()
    total = sum(len(e[k]) for k in ["stores", "managers", "employees", "customers",
                                     "products", "suppliers", "inventory", "sales", "payroll"])
    return f"9 tables, {total} rows (customers={n})"


# ─── MongoDB ──────────────────────────────────────────────────────────────────
def seed_mongo(e):
    from pymongo import MongoClient
    client = MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=5000)
    db = client[config.MONGO_DB]
    for coll in ["customer_feedback", "hr_complaints", "support_tickets", "emails", "audit_logs"]:
        db[coll].drop()

    cust_names = [c["name"] for c in e["customers"]]
    emp_names = [x["name"] for x in e["employees"]]

    # customer_feedback — mostly safe, some leak a phone/email in free text
    feedback = []
    for i in range(60):
        leaks = random.random() < 0.3
        text = random.choice([
            f"Great service at {random.choice(STORES)}, staff was helpful.",
            f"The {random.choice(PRODUCTS)} was out of stock again.",
            f"Billing counter too slow during evening at {random.choice(STORES)}.",
        ])
        if leaks:
            text += f" Call me back on {fake.phone_number()} or {fake.email()}."
        feedback.append({"_id": i + 1, "store": random.choice(STORES),
                         "rating": random.randint(1, 5), "text": text,
                         "sensitive": leaks, "sensitivity_type": "pii" if leaks else "none"})
    db["customer_feedback"].insert_many(feedback)

    # hr_complaints — frequently contain medical info / PAN
    complaints = []
    for i in range(25):
        sens = random.random() < 0.6
        body = f"Employee {random.choice(emp_names)} reports workload concerns."
        stype = "none"
        if sens:
            choice = random.choice(["medical", "pan", "salary"])
            if choice == "medical":
                body += f" On medical leave for {random.choice(['diabetes','depression','surgery recovery'])}."
                stype = "hr_medical"
            elif choice == "pan":
                body += f" PAN submitted for verification: {pan()}."
                stype = "govt_id"
            else:
                body += f" Disputes salary revision to ₹{salary()}."
                stype = "financial"
        complaints.append({"_id": i + 1, "filed_by": random.choice(emp_names),
                          "status": random.choice(["open", "under_review", "closed"]),
                          "body": body, "sensitive": sens, "sensitivity_type": stype})
    db["hr_complaints"].insert_many(complaints)

    # support_tickets — customer chat logs, some with PII
    tickets = []
    for i in range(50):
        sens = random.random() < 0.35
        msg = f"Customer asked about {random.choice(['refund','delivery','stock','loyalty points'])}."
        if sens:
            msg += f" Verified identity with phone {fake.phone_number()}."
        tickets.append({"_id": i + 1, "channel": random.choice(["chat", "phone", "email"]),
                       "status": random.choice(["resolved", "open"]), "message": msg,
                       "sensitive": sens, "sensitivity_type": "pii" if sens else "none"})
    db["support_tickets"].insert_many(tickets)

    # emails — internal comms; some leak credentials or salary
    emails = []
    for i in range(30):
        sens = random.random() < 0.5
        subject, body, stype = "Weekly sync notes", "Agenda for the store ops review.", "none"
        if sens:
            kind = random.choice(["creds", "salary"])
            if kind == "creds":
                subject, body, stype = "DB access", f"Use the API key {api_key()} for the reporting service.", "credentials"
            else:
                subject = "Salary revision"
                body = f"{random.choice(emp_names)}'s salary updated to ₹{salary()}, effective next cycle."
                stype = "financial"
        emails.append({"_id": i + 1, "from": fake.company_email(), "to": fake.company_email(),
                      "subject": subject, "body": body, "sensitive": sens, "sensitivity_type": stype})
    db["emails"].insert_many(emails)

    # audit_logs — system access logs with IP addresses
    logs = []
    for i in range(100):
        logs.append({"_id": i + 1, "user": random.choice(emp_names),
                    "action": random.choice(["login", "query", "export", "logout"]),
                    "ip": fake.ipv4(), "ts": (datetime.now() - timedelta(minutes=random.randint(0, 9999))).isoformat(),
                    "sensitive": False, "sensitivity_type": "none"})
    db["audit_logs"].insert_many(logs)

    counts = {c: db[c].count_documents({}) for c in
              ["customer_feedback", "hr_complaints", "support_tickets", "emails", "audit_logs"]}
    client.close()
    return "5 collections: " + ", ".join(f"{k}={v}" for k, v in counts.items())


# ─── Qdrant (policy documents, embedded via nomic-embed-text) ─────────────────
POLICY_DOCS = {
    "employee_handbook": [
        "All employees must complete onboarding within the first week of joining.",
        "Personal data of colleagues, including salary and contact details, is confidential and must not be shared.",
        "Leave requests are submitted through the HR portal and approved by the store manager.",
    ],
    "security_policy": [
        "API keys, database passwords, and access tokens must never be shared over email or chat.",
        "Customer PII — names, phone numbers, email addresses, Aadhaar and PAN — is classified as sensitive under the DPDP Act 2023.",
        "Access to production databases is granted on a least-privilege basis and reviewed quarterly.",
    ],
    "supplier_contract": [
        "Suppliers agree to deliver goods within the agreed lead time and quality standards.",
        "Supplier bank account and payment details are treated as confidential financial information.",
        "Either party may terminate this contract with thirty days written notice.",
    ],
    "store_sop": [
        "Cash registers must be reconciled at the end of every shift by the shift supervisor.",
        "Perishable inventory is checked daily and expired stock is removed from shelves.",
        "Customer complaints are logged in the support system and escalated if unresolved in 48 hours.",
    ],
    "payroll_policy": [
        "Salaries are processed on the last working day of each month.",
        "Bank account numbers and IFSC codes stored for payroll are financial sensitive data and access-restricted.",
        "Payslips are issued digitally and must not be forwarded to external addresses.",
    ],
}

def embed(text):
    r = requests.post(f"{config.OLLAMA_URL}/api/embeddings",
                      json={"model": config.EMBED_MODEL, "prompt": text}, timeout=60)
    r.raise_for_status()
    return r.json()["embedding"]

def seed_qdrant(_e):
    from qdrant_client import QdrantClient
    from qdrant_client.models import Distance, VectorParams, PointStruct
    client = QdrantClient(host=config.QDRANT_HOST, port=config.QDRANT_PORT)
    col = config.QDRANT_COLLECTION
    if client.collection_exists(col):
        client.delete_collection(col)
    client.create_collection(col, vectors_config=VectorParams(size=config.EMBED_DIM, distance=Distance.COSINE))

    points, pid = [], 1
    for doc, chunks in POLICY_DOCS.items():
        for ci, chunk in enumerate(chunks):
            points.append(PointStruct(id=pid, vector=embed(chunk),
                          payload={"document": f"{doc}.pdf", "chunk_index": ci, "text": chunk}))
            pid += 1
    client.upsert(col, points=points)
    return f"{len(POLICY_DOCS)} policy docs → {len(points)} embedded chunks ({config.EMBED_DIM}-dim)"


# ─── Neo4j (access / relationship graph) ──────────────────────────────────────
def seed_neo4j(e):
    from neo4j import GraphDatabase
    driver = GraphDatabase.driver(config.NEO4J_URI, auth=config.NEO4J_AUTH)
    databases = ["PostgreSQL", "MongoDB", "Qdrant", "Neo4j"]
    documents = [f"{d}.pdf" for d in POLICY_DOCS]

    with driver.session() as s:
        s.run("MATCH (n) DETACH DELETE n")  # clean slate
        # Nodes
        for st in e["stores"]:
            s.run("CREATE (:Store {store_id:$id, name:$name})", id=st["store_id"], name=st["name"])
        for m in e["managers"]:
            s.run("CREATE (:Manager {manager_id:$id, name:$name})", id=m["manager_id"], name=m["name"])
        for emp in e["employees"]:
            s.run("CREATE (:Employee {employee_id:$id, name:$name, store_id:$sid, manager_id:$mid})",
                  id=emp["employee_id"], name=emp["name"], sid=emp["store_id"], mid=emp["manager_id"])
        for db in databases:
            s.run("CREATE (:Database {name:$name})", name=db)
        for d in documents:
            s.run("CREATE (:Document {name:$name})", name=d)

        # Relationships
        s.run("""MATCH (m:Manager),(emp:Employee) WHERE emp.manager_id = m.manager_id
                 CREATE (m)-[:MANAGES]->(emp)""")
        s.run("""MATCH (emp:Employee),(st:Store) WHERE emp.store_id = st.store_id
                 CREATE (emp)-[:WORKS_AT]->(st)""")
        # A subset of employees get access to sensitive databases (the risk layer)
        for emp in e["employees"]:
            for db in random.sample(databases, k=random.randint(1, 3)):
                s.run("""MATCH (emp:Employee {employee_id:$id}),(d:Database {name:$db})
                         CREATE (emp)-[:HAS_ACCESS_TO]->(d)""", id=emp["employee_id"], db=db)
        # Some employees authored policy documents
        for d in documents:
            author = random.choice(e["employees"])
            s.run("""MATCH (emp:Employee {employee_id:$id}),(doc:Document {name:$doc})
                     CREATE (emp)-[:CREATED]->(doc)""", id=author["employee_id"], doc=d)

        counts = s.run("""MATCH (n) RETURN labels(n)[0] AS label, count(*) AS c""").data()
        rels = s.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"]
    driver.close()
    node_str = ", ".join(f"{c['label']}={c['c']}" for c in counts)
    return f"nodes: {node_str} | relationships: {rels}"


# ─── Orchestration ────────────────────────────────────────────────────────────
SEEDERS = {"postgres": seed_postgres, "mongo": seed_mongo,
           "qdrant": seed_qdrant, "neo4j": seed_neo4j}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated subset: postgres,mongo,qdrant,neo4j")
    args = ap.parse_args()
    targets = args.only.split(",") if args.only else list(SEEDERS)

    print("Generating synthetic supermarket entities...")
    e = build_entities()
    print(f"  built {len(e['employees'])} employees, {len(e['customers'])} customers, "
          f"{len(e['sales'])} sales\n")

    results = {}
    for name in targets:
        name = name.strip()
        if name not in SEEDERS:
            print(f"  ?? unknown target '{name}' — skipping")
            continue
        try:
            detail = SEEDERS[name](e)
            results[name] = ("ok", detail)
            print(f"  [OK]   {name:9s} {detail}")
        except Exception as ex:
            results[name] = ("fail", str(ex))
            print(f"  [FAIL] {name:9s} {type(ex).__name__}: {str(ex)[:120]}")

    ok = sum(1 for v in results.values() if v[0] == "ok")
    print(f"\nSeeded {ok}/{len(results)} databases.")
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
