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
🔲 Coming in Phase 2
