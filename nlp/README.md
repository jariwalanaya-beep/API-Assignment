# NLP — RAG Pipeline & Entity Detection

**Assignment:** Natural Language Processing  
**Phase:** 3

## Goal
Two NLP components:

### 1. PII Entity Extractor
Extract named entities from flagged text:
- Names, email addresses, phone numbers, bank accounts, PAN/Aadhaar

### 2. RAG Pipeline (Retrieval-Augmented Generation)
Chat with policy documents stored in Qdrant:
- Employee handbook, security policy, supplier contracts, payroll policy
- User asks: "What data is considered sensitive?" → retrieves relevant chunks → qwen3:14b answers with citation

### 3. Risk Explainer
When the ML classifier flags a record as sensitive, NLP explains *why* in plain English:
- "This record contains an email address and phone number — classified as PII under DPDP Act 2023."

## Why this satisfies the NLP assignment
- Named Entity Recognition (NER)
- RAG architecture (chunking, embedding, retrieval, generation)
- Text classification with explanation
- Uses `nomic-embed-text` (768-dim) for vector embeddings
- Uses `qwen3:14b` as the generator

## Status
🔲 Coming in Phase 3
