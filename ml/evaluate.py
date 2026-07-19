#!/usr/bin/env python3
"""
Phase 2 — Evaluate fine-tuned LoRA classifier vs zero-shot baseline.
Supermarket Data Governance Platform
"""

import json
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForSequenceClassification, AutoTokenizer, BitsAndBytesConfig
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix

BASE_MODEL = Path(__file__).parent / "models" / "phi3-mini-base"
ADAPTER = Path(__file__).parent / "models" / "phi3-mini-sensitive-lora"
DATA_DIR = Path(__file__).parent.parent / "dataset" / "data"


def load_test_set():
    records = [json.loads(line) for line in open(DATA_DIR / "test.jsonl")]
    return [r["text"] for r in records], [r["label"] for r in records]


def predict(model, tokenizer, texts, batch_size=16):
    device = next(model.parameters()).device
    preds = []
    model.eval()
    with torch.no_grad():
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            inputs = tokenizer(batch, truncation=True, max_length=256, padding=True, return_tensors="pt").to(device)
            logits = model(**inputs).logits
            preds.extend(logits.argmax(dim=-1).cpu().tolist())
    return preds


def report(name, y_true, y_pred):
    acc = accuracy_score(y_true, y_pred)
    precision, recall, f1, _ = precision_recall_fscore_support(y_true, y_pred, average="binary")
    cm = confusion_matrix(y_true, y_pred)
    print(f"\n=== {name} ===")
    print(f"  accuracy={acc:.4f}  precision={precision:.4f}  recall={recall:.4f}  f1={f1:.4f}")
    print(f"  confusion_matrix (rows=true, cols=pred):\n{cm}")
    return {"accuracy": acc, "precision": precision, "recall": recall, "f1": f1}


def main():
    texts, labels = load_test_set()
    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    device = "cuda" if torch.cuda.is_available() else "cpu"

    # 4-bit load — keeps each model's VRAM footprint to ~2-3GB (matches train.py's QLoRA setup)
    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16,
        bnb_4bit_use_double_quant=True,
    )

    # Baseline: raw base model, randomly-initialized classification head (zero-shot proxy)
    baseline_model = AutoModelForSequenceClassification.from_pretrained(
        BASE_MODEL, num_labels=2, quantization_config=bnb_config, torch_dtype=torch.bfloat16, device_map=device
    )
    baseline_model.config.pad_token_id = tokenizer.pad_token_id
    baseline_preds = predict(baseline_model, tokenizer, texts)
    baseline_metrics = report("Baseline (base model, untrained head)", labels, baseline_preds)
    del baseline_model
    torch.cuda.empty_cache()

    # Fine-tuned: base model + LoRA adapter
    ft_model = AutoModelForSequenceClassification.from_pretrained(
        BASE_MODEL, num_labels=2, quantization_config=bnb_config, torch_dtype=torch.bfloat16, device_map=device
    )
    ft_model.config.pad_token_id = tokenizer.pad_token_id
    ft_model = PeftModel.from_pretrained(ft_model, ADAPTER)
    ft_preds = predict(ft_model, tokenizer, texts)
    ft_metrics = report("Fine-tuned (LoRA adapter)", labels, ft_preds)

    print("\n=== Comparison ===")
    print(f"{'metric':<12}{'baseline':<12}{'fine-tuned':<12}{'delta':<10}")
    for k in ["accuracy", "precision", "recall", "f1"]:
        delta = ft_metrics[k] - baseline_metrics[k]
        print(f"{k:<12}{baseline_metrics[k]:<12.4f}{ft_metrics[k]:<12.4f}{delta:+.4f}")


if __name__ == "__main__":
    main()
