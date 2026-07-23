#!/usr/bin/env python3
"""
Risk explainer — turns a classifier verdict + detected entities into a plain-
English explanation of *why* a record is risky, plus a severity score.

Two modes:
  - Deterministic (default): fast, template-based, cites the exact entities found
    and the relevant regulation. No model call — reliable for bulk audit scans.
  - LLM mode (use_llm=True): asks qwen3:14b to phrase the explanation naturally.

Bulk audits use the deterministic path (hundreds of records, must be fast and
consistent); a single drill-down in the UI can use the LLM path for nicer prose.
"""

import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from db import config
from nlp.entity_detector import detect_entities, summarize

# Human-readable descriptions + severity weight per sensitivity type.
TYPE_INFO = {
    "govt_id":     ("government identifiers (PAN/Aadhaar)", 5, "DPDP Act 2023"),
    "credentials": ("secrets/credentials (API keys, tokens)", 5, "internal security policy"),
    "financial":   ("financial data (bank account, IFSC, salary)", 4, "DPDP Act 2023"),
    "pii":         ("personal data (name, email, phone, address)", 3, "DPDP Act 2023"),
    "hr_medical":  ("health/HR-sensitive information", 4, "DPDP Act 2023"),
    "none":        ("no sensitive entities", 0, ""),
}

ENTITY_LABEL = {
    "email": "an email address", "phone_in": "a phone number", "pan": "a PAN",
    "aadhaar": "an Aadhaar number", "ifsc": "an IFSC code", "credit_card": "a card number",
    "bank_account": "a bank account number", "api_key": "an API key/secret",
    "ip_address": "an IP address",
}


def _severity(entities) -> tuple[int, str]:
    if not entities:
        return 0, "none"
    score = max(TYPE_INFO[e["sensitivity_type"]][1] for e in entities)
    level = {0: "none", 1: "low", 2: "low", 3: "medium", 4: "high", 5: "critical"}[score]
    return score, level


def explain(text: str, label: int | None = None, confidence: float | None = None,
            use_llm: bool = False) -> dict:
    """Explain why `text` is (or isn't) sensitive. `label`/`confidence` optional (from classifier)."""
    entities = detect_entities(text)
    summary = summarize(entities)
    score, level = _severity(entities)

    if not entities:
        explanation = "No sensitive entities detected in this record."
    else:
        found = ", ".join(dict.fromkeys(ENTITY_LABEL.get(e["type"], e["type"]) for e in entities))
        types = sorted({e["sensitivity_type"] for e in entities}, key=lambda t: -TYPE_INFO[t][1])
        regs = sorted({TYPE_INFO[t][2] for t in types if TYPE_INFO[t][2]})
        desc = "; ".join(TYPE_INFO[t][0] for t in types)
        explanation = (f"This record contains {found} — classified as {desc}. "
                       f"Regulated under {', '.join(regs)}.")

    if use_llm and entities:
        explanation = _llm_phrase(text, explanation)

    return {
        "label": label, "confidence": confidence,
        "sensitivity_types": sorted({e["sensitivity_type"] for e in entities}) or ["none"],
        "primary_sensitivity_type": max(
            (e["sensitivity_type"] for e in entities),
            key=lambda t: TYPE_INFO[t][1], default="none"),
        "severity_score": score, "severity_level": level,
        "entities": entities, "entity_summary": summary,
        "explanation": explanation,
    }


def _llm_phrase(text: str, deterministic: str) -> str:
    prompt = (
        "Rewrite the following data-governance finding as one clear sentence for a "
        "compliance report. Keep it factual, do not invent details.\n\n"
        f"Record: {text}\nFinding: {deterministic}\n\nOne-sentence explanation:"
    )
    try:
        r = requests.post(f"{config.OLLAMA_URL}/api/generate",
                          json={"model": config.GEN_MODEL, "prompt": prompt, "stream": False,
                                "think": False, "options": {"temperature": 0.2},
                                "keep_alive": config.OLLAMA_KEEP_ALIVE}, timeout=120)
        r.raise_for_status()
        return r.json()["response"].strip()
    except Exception:
        return deterministic  # fall back to deterministic phrasing on any error


if __name__ == "__main__":
    for s in [
        "payroll: bank_account 987654321012 ifsc HDFC0001234 salary 85000",
        "Contact Rajesh at raj@gmail.com or +91 98765 43210, PAN ABCDE1234F",
        "product_name=Amul Butter, category=Dairy, price=52.00",
    ]:
        r = explain(s)
        print(f"\n{s}\n   [{r['severity_level'].upper()}] {r['explanation']}")
