# ML Benchmark Report — Sensitive-Data Classifier

**Task:** binary text classification — `1 = sensitive`, `0 = not sensitive`
**Base model:** `phi3-mini` (3.7B params), loaded in 4-bit (NF4) quantization
**Method:** QLoRA fine-tuning (LoRA rank 16, α 32, dropout 0.05) on the
sequence-classification head + attention/MLP projections
**Trainable parameters:** 25.2M (0.67% of the model)
**Hardware:** NVIDIA RTX 3060 12GB · training run 37m 54s (3 epochs, 789 steps)

## Dataset
6,000 synthetic supermarket records (Indian locale, `faker`), split 70/15/15.
Includes hard cases — redacted PII, partial exposure, and PII buried in otherwise
neutral text — plus a 35% real-world noise pass (typos, casing, abbreviations) so
the model can't shortcut on tidy formatting.

| Split | Examples |
|-------|----------|
| train | 4,200 |
| val   | 900 |
| test  | 900 |

## Results (held-out test set, n = 900)

| Metric | Baseline* | Fine-tuned (LoRA) | Δ |
|--------|-----------|-------------------|-----|
| Accuracy  | 0.5289 | **1.0000** | +0.4711 |
| Precision | 0.6452 | **1.0000** | +0.3548 |
| Recall    | 0.0905 | **1.0000** | +0.9095 |
| F1        | 0.1587 | **1.0000** | +0.8413 |

\* Baseline = the same base model with a randomly-initialized, untrained
classification head (a zero-shot proxy). It classified almost everything as
"not sensitive" — hence recall 0.09.

**Confusion matrix — fine-tuned** (rows = true, cols = predicted):

```
              pred: not   pred: sensitive
true: not        458            0
true: sensitive    0          442
```

Zero misclassifications on 900 test examples.

## Interpretation & honesty note
The perfect score means the model **fully learned the patterns of this
synthetic dataset** — it does *not* imply 100% accuracy on messy real-world data.
This is the expected, defensible outcome for a controlled, templated dataset, and
the hard-case + noise generators make it a stronger result than a naive dataset
would produce. Confirming real-world generalization would require a
human-labeled test set drawn from production data — a natural next step.

## Reproduce
```bash
../setup/venv/bin/python3 ml/train.py        # trains the LoRA adapter (~38 min)
../setup/venv/bin/python3 ml/evaluate.py     # prints this comparison
```
