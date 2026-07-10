# API — FastAPI Backend

**Assignment:** API Development  
**Phase:** 4

## Goal
A FastAPI server that ties ML + NLP together and exposes everything as REST endpoints.

## Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/classify` | Classify a text snippet as sensitive or not |
| `GET` | `/audit-report` | Run the DB scanner across all 4 databases |
| `POST` | `/chat-doc` | Ask a question — RAG answers from policy docs |
| `GET` | `/risk-graph` | Query Neo4j: who has access to sensitive data |
| `GET` | `/health` | System status: GPU stats, DB connections |

## Example Request
```bash
curl -X POST http://localhost:8000/classify \
  -H "Content-Type: application/json" \
  -d '{"text": "employee salary ₹85000 bank_account 9876543210 ifsc HDFC0001234"}'

# Response:
{
  "label": 1,
  "confidence": 0.97,
  "sensitivity_type": "financial",
  "explanation": "Contains salary amount, bank account number, and IFSC code."
}
```

## Why this satisfies the API assignment
- RESTful design with proper HTTP methods and status codes
- Pydantic request/response validation
- Swagger UI auto-generated at `/docs`
- Connects to real databases (PostgreSQL, MongoDB, Qdrant, Neo4j)
- Calls ML and NLP engines internally

## Stack
- **FastAPI** — API framework
- **Uvicorn** — ASGI server
- **Pydantic** — data validation

## Status
🔲 Coming in Phase 4
