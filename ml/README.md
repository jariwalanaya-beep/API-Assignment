# ML — Sensitive Data Classifier

**Assignment:** Machine Learning  
**Phase:** 2

## Goal
Fine-tune `phi3:mini` (via LoRA/QLoRA) to classify text as:
- `1` — sensitive (PII, financial, credentials, HR/medical, govt ID)  
- `0` — not sensitive (product info, inventory, neutral text)

## Why this satisfies the ML assignment
- Supervised classification on a labeled dataset
- LoRA fine-tuning (parameter-efficient training)
- Evaluation: accuracy, precision, recall, F1, confusion matrix
- Baseline comparison: fine-tuned model vs raw phi3:mini (zero-shot prompting)

## Input
`../dataset/data/train.jsonl` — 4200 labeled examples

## Deliverables
- Trained LoRA adapter saved to `models/`
- `evaluate.py` output: benchmark table comparing fine-tuned vs baseline
- Training loss curve

## Status
✅ Complete — LoRA adapter trained (`models/phi3-mini-sensitive-lora/`).
**Fine-tuned F1 = 1.00 vs baseline 0.16** on the 900-example test set.
Full results: [benchmark_report.md](benchmark_report.md).

- `train.py` — QLoRA fine-tune (25.2M trainable params, ~38 min on RTX 3060)
- `evaluate.py` — fine-tuned vs baseline benchmark
- `classifier.py` — reusable inference wrapper used by the API
