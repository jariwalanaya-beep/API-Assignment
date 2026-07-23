#!/usr/bin/env python3
"""
PII / sensitive-entity extractor (Named Entity Recognition).

Once the ML classifier flags a record as sensitive, this pinpoints *which*
entities make it sensitive — email, phone, PAN, Aadhaar, bank account, IFSC,
credit card, API keys/secrets. Regex-based because these entities have strict,
well-known formats (especially Indian govt IDs), which makes detection precise
and fully explainable — exactly what a governance audit needs.
"""

import re

# ─── Patterns (ordered — more specific govt IDs before generic numbers) ───────
PATTERNS = [
    ("email",        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",           "pii"),
    ("pan",          r"\b[A-Z]{5}[0-9]{4}[A-Z]\b",                                     "govt_id"),
    ("aadhaar",      r"\b[2-9]\d{3}\s?\d{4}\s?\d{4}\b",                                "govt_id"),
    ("ifsc",         r"\b[A-Z]{4}0[A-Z0-9]{6}\b",                                      "financial"),
    ("credit_card",  r"\b(?:\d[ -]?){13,16}\b",                                        "financial"),
    ("phone_in",     r"(?:(?:\+|0{0,2})91[\s-]?)?[6-9]\d{9}\b",                        "pii"),
    ("api_key",      r"\b(?:sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|AKIA[A-Z0-9]{16})\b", "credentials"),
    ("bank_account", r"\b\d{11,16}\b",                                                 "financial"),
    ("ip_address",   r"\b(?:\d{1,3}\.){3}\d{1,3}\b",                                   "pii"),
]

# Longer matches win when spans overlap (e.g. a 16-digit card vs a bank-account
# sub-match), and govt IDs outrank generic numeric patterns at equal length.
TYPE_PRIORITY = {"govt_id": 3, "credentials": 3, "financial": 2, "pii": 1}


def detect_entities(text: str) -> list[dict]:
    """Return non-overlapping detected entities, each {type, value, sensitivity_type, span}."""
    candidates = []
    for name, pattern, stype in PATTERNS:
        for m in re.finditer(pattern, text):
            value = m.group().strip()
            if name == "ip_address" and not _valid_ip(value):
                continue
            candidates.append({"type": name, "value": value, "sensitivity_type": stype,
                               "span": (m.start(), m.end())})

    # Resolve overlaps: prefer longer span, then higher type priority.
    candidates.sort(key=lambda c: (c["span"][1] - c["span"][0], TYPE_PRIORITY[c["sensitivity_type"]]),
                    reverse=True)
    chosen, used = [], []
    for c in candidates:
        s, e = c["span"]
        if any(not (e <= us or s >= ue) for us, ue in used):
            continue  # overlaps an already-chosen span
        chosen.append(c)
        used.append((s, e))

    chosen.sort(key=lambda c: c["span"][0])
    return chosen


def _valid_ip(value: str) -> bool:
    parts = value.split(".")
    return len(parts) == 4 and all(p.isdigit() and 0 <= int(p) <= 255 for p in parts)


def summarize(entities: list[dict]) -> dict:
    """Aggregate detected entities into counts by sensitivity type."""
    by_type: dict[str, int] = {}
    for e in entities:
        by_type[e["sensitivity_type"]] = by_type.get(e["sensitivity_type"], 0) + 1
    return {"count": len(entities), "by_type": by_type,
            "types_found": sorted({e["type"] for e in entities})}


if __name__ == "__main__":
    samples = [
        "Contact Rajesh at raj.kumar@gmail.com or +91 98765 43210, PAN ABCDE1234F",
        "payroll: bank_account 987654321012 ifsc HDFC0001234 salary 85000",
        "Login from 192.168.1.42 using key sk-a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6",
        "product_name=Amul Butter, category=Dairy, price=52.00",
    ]
    for s in samples:
        ents = detect_entities(s)
        print(f"\n{s}")
        for e in ents:
            print(f"   • {e['type']:12s} ({e['sensitivity_type']:11s}) → {e['value']}")
        print(f"   summary: {summarize(ents)}")
