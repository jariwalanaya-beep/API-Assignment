#!/usr/bin/env python3
"""
Reusable inference wrapper around the fine-tuned LoRA classifier.

The API loads this once at startup (the model + adapter take a few seconds and
~2-3GB VRAM), then calls .predict() per request. Keeping it here means the API,
the audit scanner, and any script all classify text the exact same way.
"""

import threading
from pathlib import Path

import torch
import torch.nn.functional as F
from peft import PeftModel
from transformers import AutoModelForSequenceClassification, AutoTokenizer, BitsAndBytesConfig

BASE_MODEL = Path(__file__).parent / "models" / "phi3-mini-base"
ADAPTER = Path(__file__).parent / "models" / "phi3-mini-sensitive-lora"

LABELS = {0: "not_sensitive", 1: "sensitive"}


class SensitiveDataClassifier:
    """Loads the base model + LoRA adapter once; thread-safe predict()."""

    def __init__(self):
        self.tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
        if self.tokenizer.pad_token is None:
            self.tokenizer.pad_token = self.tokenizer.eos_token

        device = "cuda" if torch.cuda.is_available() else "cpu"
        bnb = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True,
        )
        model = AutoModelForSequenceClassification.from_pretrained(
            BASE_MODEL, num_labels=2, quantization_config=bnb,
            torch_dtype=torch.bfloat16, device_map=device,
        )
        model.config.pad_token_id = self.tokenizer.pad_token_id
        self.model = PeftModel.from_pretrained(model, ADAPTER)
        self.model.eval()
        self.device = next(self.model.parameters()).device
        self._lock = threading.Lock()

    @torch.no_grad()
    def predict(self, text: str) -> dict:
        """Classify one string → {label, label_name, confidence}."""
        return self.predict_batch([text])[0]

    @torch.no_grad()
    def predict_batch(self, texts: list[str], batch_size: int = 16) -> list[dict]:
        # Process in sub-batches so a large audit scan doesn't balloon activation
        # memory into a multi-GB spike that starves qwen3 (needed by /chat-doc) of
        # VRAM. Cache is released afterwards to keep the resident footprint at the
        # weights (~3GB) between calls.
        preds_all, conf_all = [], []
        with self._lock:
            for i in range(0, len(texts), batch_size):
                chunk = texts[i:i + batch_size]
                inputs = self.tokenizer(
                    chunk, truncation=True, max_length=256, padding=True, return_tensors="pt"
                ).to(self.device)
                probs = F.softmax(self.model(**inputs).logits, dim=-1)
                conf, preds = probs.max(dim=-1)
                preds_all.extend(preds.cpu().tolist())
                conf_all.extend(conf.cpu().tolist())
            if self.device.type == "cuda":
                torch.cuda.empty_cache()
        return [{"label": p, "label_name": LABELS[p], "confidence": round(c, 4)}
                for p, c in zip(preds_all, conf_all)]


# ─── Module-level singleton so every importer shares one loaded model ──────────
_classifier = None
_init_lock = threading.Lock()

def get_classifier() -> SensitiveDataClassifier:
    global _classifier
    if _classifier is None:
        with _init_lock:
            if _classifier is None:
                _classifier = SensitiveDataClassifier()
    return _classifier


if __name__ == "__main__":
    clf = get_classifier()
    samples = [
        "employee salary 85000 bank_account 9876543210 ifsc HDFC0001234",
        "product_name=Amul Butter, category=Dairy, price=52.00, stock=120",
        "Call me back on +91 98765 43210 or email me at raj@example.com",
        "Weekly inventory audit at FreshMart Andheri completed, no discrepancies.",
    ]
    for s in samples:
        r = clf.predict(s)
        print(f"[{r['label_name']:14s} {r['confidence']:.3f}]  {s[:60]}")
