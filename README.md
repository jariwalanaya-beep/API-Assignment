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
| **Phase 0** | Environment setup (Ollama, 4 DBs, GPU verification) | ✅ 9/10 (Postgres auth pending) |
| **Phase 1** | Synthetic dataset: 6000 labeled examples | ✅ Complete |
| **Phase 2** | Fine-tune phi3:mini classifier (LoRA) | 🔲 Next |
| **Phase 3** | NLP: RAG pipeline + entity extraction | 🔲 Pending |
| **Phase 4** | FastAPI server with all endpoints | 🔲 Pending |
| **Phase 5** | Dashboard: charts, risk heatmap, GPU stats | 🔲 Pending |
| **Phase 6** | Benchmarking report | 🔲 Pending |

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

## Subject Mapping (for report)

This project satisfies 4 separate college assignments simultaneously:

- **ML assignment** → `ml/` directory — training, LoRA fine-tuning, evaluation metrics
- **API assignment** → `api/` directory — FastAPI, REST endpoints, Swagger docs
- **NLP assignment** → `nlp/` directory — RAG, entity recognition, text classification
- **DV assignment** → `dashboard/` directory — charts, heatmaps, real-time stats
