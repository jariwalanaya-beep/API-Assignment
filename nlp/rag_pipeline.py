#!/usr/bin/env python3
"""
RAG pipeline — chat with the company's policy documents.

Flow (standard retrieval-augmented generation):
    question → embed (nomic-embed-text) → retrieve top-k chunks from Qdrant
             → build grounded prompt → generate answer (qwen3:14b)
             → return answer + citations

Grounding the answer in retrieved policy text (and returning citations) is what
separates this from just asking the LLM — the answer is traceable to a source
document, which is what a governance/compliance use-case requires.
"""

import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from db import config


def embed(text: str) -> list[float]:
    # keep_alive=0 → unload the embed model right after, so it never competes for
    # VRAM with qwen3 + the resident classifier on a 12GB card.
    r = requests.post(f"{config.OLLAMA_URL}/api/embeddings",
                      json={"model": config.EMBED_MODEL, "prompt": text,
                            "keep_alive": config.OLLAMA_KEEP_ALIVE}, timeout=60)
    r.raise_for_status()
    return r.json()["embedding"]


def retrieve(question: str, k: int = 3) -> list[dict]:
    """Return the top-k most relevant policy chunks for the question."""
    from qdrant_client import QdrantClient
    client = QdrantClient(host=config.QDRANT_HOST, port=config.QDRANT_PORT)
    hits = client.query_points(
        config.QDRANT_COLLECTION, query=embed(question), limit=k, with_payload=True
    ).points
    return [{"document": h.payload["document"], "text": h.payload["text"],
             "score": round(h.score, 4)} for h in hits]


def generate(question: str, chunks: list[dict]) -> str:
    context = "\n".join(f"[{i+1}] ({c['document']}) {c['text']}" for i, c in enumerate(chunks))
    prompt = (
        "You are a data-governance assistant. Answer the question using ONLY the "
        "policy excerpts below. Cite the source document in brackets. If the excerpts "
        "do not contain the answer, say so.\n\n"
        f"Policy excerpts:\n{context}\n\n"
        f"Question: {question}\n\nAnswer:"
    )
    r = requests.post(f"{config.OLLAMA_URL}/api/generate",
                      json={"model": config.GEN_MODEL, "prompt": prompt, "stream": False,
                            "think": False, "options": {"temperature": 0.2},
                            "keep_alive": config.OLLAMA_KEEP_ALIVE},
                      timeout=180)
    r.raise_for_status()
    return r.json()["response"].strip()


def answer_question(question: str, k: int = 3) -> dict:
    """Full RAG: retrieve → generate → return answer with citations."""
    chunks = retrieve(question, k=k)
    answer = generate(question, chunks)
    citations = sorted({c["document"] for c in chunks})
    return {"question": question, "answer": answer, "citations": citations, "sources": chunks}


if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) or "What data is considered sensitive under company policy?"
    result = answer_question(q)
    print(f"\nQ: {result['question']}\n")
    print(f"A: {result['answer']}\n")
    print(f"Citations: {', '.join(result['citations'])}")
    print("\nRetrieved chunks:")
    for c in result["sources"]:
        print(f"   [{c['score']}] {c['document']}: {c['text'][:70]}...")
