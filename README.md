# AI Data Governance Platform
### Supermarket Sensitive Data Detection & Risk Analysis

> A unified college project connecting **Machine Learning**, **API Development**,
> **Natural Language Processing**, and **Data Visualization** into one working system.

---

## What We Are Building

A platform that scans a supermarket's databases (PostgreSQL, MongoDB, Qdrant, Neo4j),
detects sensitive data (PII, financial records, credentials, HR complaints), and displays
risk reports on a live dashboard — all running **100% locally** on a single machine
with an NVIDIA GPU.

**The core idea:** most companies store sensitive data (employee salaries, customer
phone numbers, API keys) mixed in with safe data (product prices, inventory counts).
This platform finds the sensitive data automatically using a fine-tuned ML classifier,
explains *why* it's risky using NLP, exposes everything through an API, and shows it
in a visual dashboard.

---

## Why This Matters (The Real-World Problem)

**RAG agents are exploding right now — and that's exactly the problem.**

Every company is racing to connect LLMs and RAG agents to their internal
databases. It's a huge advantage: an employee can ask *"what were last quarter's
sales in Pune?"* in plain English and get an instant answer, with no SQL, no
analyst, no waiting.

But the very thing that makes a RAG agent useful — **it can read everything** —
is also what makes it dangerous: **it can expose everything.** The same agent
that answers a sales question can, if nobody is guarding it, just as easily
answer *"what is the store manager's salary?"* or *"give me a customer's phone
number and bank account."* The sensitive data was always sitting in the
database, mixed in with the safe data — the AI agent just made it trivially easy
to pull out.

> **The advantage and the risk are the same capability.** Connecting AI to
> company data unlocks enormous value *and* turns every unguarded database into a
> potential leak. That is the central tension of enterprise AI in 2026.

This is now a legal problem too. Under India's **DPDP Act 2023** (and GDPR
globally), a company is responsible for knowing where its sensitive data lives
and controlling who — or what — can access it. "The AI agent leaked it" is not a
defense.

**This platform is the guardrail.** Before you point an AI agent at your data,
you need to *know what's sensitive in there.* It scans the databases, uses a
fine-tuned classifier to flag sensitive records (PII, financial, credentials,
government IDs), explains *why* each one is risky, and shows on a live dashboard
**who has access to what** — so the value of AI-on-your-data can be unlocked
without the leak. It's data governance built for the RAG era.

---

## How the 4 Subjects Connect

```
                    ┌─────────────────────────────────────┐
                    │        Supermarket Databases         │
                    │  PostgreSQL · MongoDB · Qdrant · Neo4j │
                    └──────────────────┬──────────────────┘
                                       │ raw data
                    ┌──────────────────▼──────────────────┐
                    │           ML Engine                   │  ← ML Assignment
                    │  Fine-tuned phi3:mini classifier      │
                    │  Sensitive (1) vs Not Sensitive (0)  │
                    └──────────────────┬──────────────────┘
                                       │ label + confidence
                    ┌──────────────────▼──────────────────┐
                    │           NLP Engine                  │  ← NLP Assignment
                    │  PII entity extraction (name/email/  │
                    │  phone), RAG document Q&A, risk       │
                    │  explanation ("why is this risky?")  │
                    └──────────────────┬──────────────────┘
                                       │ structured risk report
                    ┌──────────────────▼──────────────────┐
                    │           API Server (FastAPI)        │  ← API Assignment
                    │  POST /classify  GET /audit-report    │
                    │  GET /risk-graph  POST /chat-doc      │
                    └──────────────────┬──────────────────┘
                                       │ JSON responses
                    ┌──────────────────▼──────────────────┐
                    │        Dashboard (Data Viz)           │  ← DV Assignment
                    │  Risk heatmap · Sensitive data counts │
                    │  Live GPU stats · Audit timeline      │
                    └─────────────────────────────────────┘
```

| Subject | Role in This Project | Key Deliverable |
|---------|---------------------|-----------------|
| **ML** | Train a classifier to detect sensitive vs non-sensitive text from any of the 4 databases | Fine-tuned `phi3:mini` adapter + accuracy benchmark vs baseline |
| **API** | FastAPI server that exposes classification, audit, and document-chat endpoints | Running API with Swagger docs at `/docs` |
| **NLP** | Extract named entities (PII), run RAG on policy documents, explain risk in plain English | Entity extractor + RAG pipeline answering "what data is risky and why?" |
| **DV** | Dashboard showing risk levels, sensitive data breakdown by type and source, live hardware stats | One-page visual app connecting all 3 engines |

---

## System Architecture

```
Hardware: i5-14600KF · RTX 3060 12GB · 30GB RAM · Ubuntu 26.04

Models (local via Ollama):
  qwen3:14b        → NLP / RAG / risk explanation
  phi3:mini        → ML classifier (fine-tuned with LoRA)
  nomic-embed-text → vector embeddings for Qdrant

Databases:
  PostgreSQL 18  → structured transactional data (9 tables)
  MongoDB 7      → semi-structured documents (5 collections)
  Qdrant         → vector store for embedded policy documents
  Neo4j 5        → graph: who has access to what sensitive data
```

---

## Database Schema

Fields marked with `*` contain sensitive data — these are what the ML classifier is trained to detect.

```
Supermarket Data Governance Platform
│
├── PostgreSQL (Structured / Transactional)
│   ├── store       — store_id, name, location, manager_id
│   ├── manager     — manager_id, name, email*, salary*, store_id
│   ├── employee    — employee_id, name, email*, salary*, manager_id
│   ├── customer    — customer_id, name, email*, phone*, address*
│   ├── product     — product_id, name, category, price
│   ├── supplier    — supplier_id, name, email*, phone*
│   ├── inventory   — inventory_id, product_id, store_id, quantity
│   ├── sales       — sale_id, customer_id, store_id, total, date
│   └── payroll     — payroll_id, employee_id, bank_account*, ifsc*, salary*
│
├── MongoDB (Semi-structured documents)
│   ├── customer_feedback  — free text reviews, sometimes contains phone/email*
│   ├── hr_complaints      — employee grievances, may contain medical/PAN info*
│   ├── support_tickets    — customer support chat logs*
│   ├── emails             — internal comms, salary revisions, credentials leaks*
│   └── audit_logs         — system access logs, IP addresses
│
├── Qdrant (Vector — embedded documents)
│   ├── employee_handbook.pdf
│   ├── security_policy.pdf
│   ├── supplier_contract.pdf
│   ├── store_sop.pdf
│   └── payroll_policy.pdf
│
└── Neo4j (Graph — relationships)
    ├── (Manager)-[:MANAGES]->(Employee)
    ├── (Employee)-[:HAS_ACCESS_TO]->(Database)
    ├── (Employee)-[:WORKS_AT]->(Store)
    ├── (Supplier)-[:SUPPLIES]->(Product)
    ├── (Customer)-[:PURCHASED]->(Product)
    └── (Employee)-[:CREATED]->(Document)
```

**Why 4 databases?**  
Each database type leaks sensitive data differently — SQL tables have structured fields,
MongoDB has free text mixed with PII, Qdrant holds full documents with embedded secrets,
and Neo4j reveals *who has access to what* (the risk relationship layer). The ML model
needs to handle all 4 shapes.

---

## Project Structure

```
AI-Data-Governance-Platform/
│
├── README.md                   ← you are here
├── .gitignore
│
├── setup/                      ← Phase 0: Environment setup & verification
│   ├── verify_phase0.py        verify all components work (GPU, models, DBs)
│   ├── setup_postgres.sh       one-time postgres auth setup (needs sudo)
│   ├── install_packages.sh     create venv + pip install
│   ├── gpu_check.sh            live GPU VRAM monitor
│   └── requirements.txt
│
├── dataset/                    ← Phase 1: Synthetic labeled dataset
│   ├── generate_dataset.py     generates 6000 labeled examples
│   ├── dataset_methodology.md  explains why synthetic data is correct here
│   └── data/                   train.jsonl · val.jsonl · test.jsonl (gitignored)
│
├── ml/                         ← Phase 2: ML Assignment
│   ├── train.py                LoRA fine-tune phi3:mini on dataset/data/train.jsonl
│   ├── evaluate.py             benchmark fine-tuned vs base model
│   └── models/                 saved adapters (gitignored)
│
├── nlp/                        ← Phase 3: NLP Assignment
│   ├── rag_pipeline.py         embed docs → Qdrant → RAG Q&A via qwen3:14b
│   ├── entity_detector.py      PII entity extraction from text
│   └── documents/              source PDFs for RAG (gitignored)
│
├── api/                        ← Phase 4: API Assignment
│   ├── main.py                 FastAPI app
│   ├── routes/
│   │   ├── classify.py         POST /classify  →  ML engine
│   │   ├── audit.py            GET  /audit-report  →  DB scanner
│   │   ├── chat.py             POST /chat-doc  →  RAG pipeline
│   │   └── graph.py            GET  /risk-graph  →  Neo4j queries
│   └── models/                 Pydantic request/response schemas
│
└── dashboard/                  ← Phase 5: Data Visualization Assignment
    ├── app.py                  Streamlit/Dash dashboard
    ├── charts/                 individual chart components
    └── templates/
```

---

## Phase Progress

| Phase | Description | Status |
|-------|-------------|--------|
| **Phase 0** | Environment setup (Ollama, 4 DBs, GPU verification) | ✅ Complete (10/10) |
| **Phase 1** | Synthetic dataset: 6000 labeled examples (+ hard cases & noise) | ✅ Complete |
| **Phase 2** | Fine-tune phi3:mini classifier (LoRA) — **F1 1.00 vs 0.16 baseline** | ✅ Complete |
| **Phase 3** | NLP: RAG pipeline + entity extraction + risk explainer | ✅ Complete |
| **Phase 4** | FastAPI server — all 5 endpoints live, Swagger at `/docs` | ✅ Complete |
| **Phase 5** | Dashboard: live risk charts, GPU stats, classify + RAG tools | ✅ Complete |
| **Phase 6** | Benchmark report ([ml/benchmark_report.md](ml/benchmark_report.md)) | ✅ Complete |

All 4 databases are seeded with a coherent synthetic supermarket dataset, so
`/audit-report` performs a **real live scan** (not a file read). See "Running the
full stack" below.

---

## Quick Start

```bash
# 1. Clone and enter project
git clone <repo-url>
cd AI-Data-Governance-Platform

# 2. Install Python dependencies
cd setup && bash install_packages.sh

# 3. One-time PostgreSQL setup (open a real terminal, needs sudo)
bash setup_postgres.sh

# 4. Start databases (Docker)
docker start mongo-local qdrant-local neo4j-local

# 5. Verify everything works
venv/bin/python3 verify_phase0.py

# 6. Regenerate dataset
cd ../dataset
../setup/venv/bin/python3 generate_dataset.py
```

---

## Running the Full Stack

From the project root, using the venv at `setup/venv`:

```bash
# 0. Databases up (Postgres service + 3 Docker containers)
sudo bash setup/setup_postgres.sh              # one-time: fixes PG auth
docker start mongo-local qdrant-local neo4j-local

# 1. Seed all 4 databases with the synthetic supermarket data
setup/venv/bin/python3 -m db.seed

# 2. Train + evaluate the classifier (Phase 2)
setup/venv/bin/python3 ml/train.py             # ~38 min on RTX 3060
setup/venv/bin/python3 ml/evaluate.py

# 3. Start the API (loads the classifier once; open http://localhost:8000/docs)
PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  setup/venv/bin/python3 -m uvicorn api.main:app --host 127.0.0.1 --port 8000

# 4. Start the dashboard (in another terminal; needs the API up)
setup/venv/bin/python3 -m streamlit run dashboard/app.py
```

**VRAM note (12GB GPU):** the API keeps the 4-bit classifier resident (~3GB).
Ollama unloads its models after each call (`OLLAMA_KEEP_ALIVE=0`) so the embed
model and `qwen3:14b` never contend for VRAM with the classifier.

### API endpoints
| Method | Endpoint | Engine |
|--------|----------|--------|
| `POST` | `/classify` | ML classifier + entity detector + risk explainer |
| `GET`  | `/audit-report` | live scan of PostgreSQL + MongoDB |
| `POST` | `/chat-doc` | RAG over policy docs (Qdrant + qwen3:14b) |
| `GET`  | `/risk-graph` | Neo4j access-risk graph |
| `GET`  | `/health` | GPU stats + DB connectivity + model state |

---

## Dataset Summary

- **6000 total examples** — realistic supermarket data, all synthetic (faker + Indian locale)
- **Labels:** `0` = not sensitive, `1` = sensitive
- **Sensitivity types:** `pii` · `financial` · `credentials` · `hr_medical` · `govt_id`
- **Data shapes:** `table_row` · `json_doc` · `free_text`
- **Split:** 70% train / 15% val / 15% test

---

## Hardware

| Component | Spec |
|-----------|------|
| CPU | Intel i5-14600KF (20 threads) |
| GPU | NVIDIA RTX 3060 12GB |
| RAM | 30.4 GB |
| Storage | 915 GB NVMe (730 GB free) |
| OS | Ubuntu 26.04 LTS |

The classifier runs on GPU (qwen3:14b uses ~5GB VRAM, phi3:mini ~2GB VRAM).
All inference is local — no cloud API calls needed after setup.

---

## Use It On Your Own Database

The classifier is **schema-agnostic** — it takes text in and returns
sensitive/not-sensitive, so it works on any database. To point the platform at
your own data instead of the seeded demo:

1. **Set your connection details** (no code change — `db/config.py` reads env vars):
   ```bash
   export PG_HOST=your-host PG_USER=you PG_PASSWORD=... PG_DBNAME=yourdb
   export MONGO_URI="mongodb://your-host:27017/"
   ```
2. **Map your tables/collections** in [api/scanner.py](api/scanner.py) — edit
   `PG_TABLES` (table → columns to scan) and `MONGO_COLLECTIONS` (collection →
   text field). That's the only code that knows your schema.
3. Start the API and hit `GET /audit-report` — it now scans *your* database.

The model itself never changes; only the connection config and the scan map do.
To classify ad-hoc text without any database, just call `POST /classify`.

## Subject Mapping (for report)

This project satisfies 4 separate college assignments simultaneously:

- **ML assignment** → `ml/` directory — training, LoRA fine-tuning, evaluation metrics
- **API assignment** → `api/` directory — FastAPI, REST endpoints, Swagger docs
- **NLP assignment** → `nlp/` directory — RAG, entity recognition, text classification
- **DV assignment** → `dashboard/` directory — charts, heatmaps, real-time stats
