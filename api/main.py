#!/usr/bin/env python3
"""
FastAPI server — the integration layer of the AI Data Governance Platform.

Ties the ML classifier, the NLP engines, and the 4 databases together behind one
REST API. The fine-tuned model is loaded once at startup (lifespan) so requests
don't pay the load cost.

Run:
    ../setup/venv/bin/python3 -m uvicorn api.main:app --reload
    # then open http://localhost:8000/docs
"""

import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from api import state
from api.routes import classify, audit, chat, graph, health


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Warm the classifier so the first /classify isn't slow. Non-fatal if it
    # fails (e.g. no GPU) — the endpoints will surface the error per-request.
    try:
        from ml.classifier import get_classifier
        get_classifier()
        state.MODEL_LOADED = True
        print("[startup] classifier loaded")
    except Exception as e:
        print(f"[startup] classifier NOT loaded: {e}")
    yield


app = FastAPI(
    title="AI Data Governance Platform API",
    description=(
        "Scans supermarket databases for sensitive data using a fine-tuned "
        "phi3-mini classifier, explains risk with NLP, answers policy questions "
        "with RAG, and exposes the access-risk graph."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)

for module in (health, classify, audit, chat, graph):
    app.include_router(module.router)


@app.get("/", tags=["system"])
def root():
    return {
        "service": "AI Data Governance Platform API",
        "docs": "/docs",
        "endpoints": ["/health", "/classify", "/audit-report", "/chat-doc", "/risk-graph"],
    }
