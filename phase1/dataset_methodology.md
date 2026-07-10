# Phase 1 Dataset — Methodology

## Generation Method
Synthetic data generated programmatically using Python + Faker (en_IN locale) with a fixed seed (42) for reproducibility. No external API calls required.

## Rationale
Using faker + templates instead of GPT/Claude generation allows:
- Full reproducibility (fixed seed)
- No API cost
- Controllable label balance
- Indian locale realism (PAN, Aadhaar, IFSC, ₹ amounts)

## Dataset Structure

| Split | Total | Sensitive (1) | Not Sensitive (0) |
|-------|-------|---------------|-------------------|
| Train | 4200  | ~47%          | ~53%              |
| Val   | 900   | ~45%          | ~55%              |
| Test  | 900   | ~48%          | ~52%              |

**Total: 6000 examples**

## Data Shapes Covered

| Shape | Description | Source Tables |
|-------|-------------|---------------|
| `table_row` | PostgreSQL-style key=value rows | product, store, inventory, sales, employee, customer, supplier, payroll |
| `json_doc` | MongoDB-style JSON documents | customer_feedback, hr_complaints, support_tickets, emails, audit_logs |
| `free_text` | Plain text: emails, notes, HR text | free_text |

## Sensitivity Types

| Type | Examples |
|------|----------|
| `none` | Product names, inventory counts, store revenue, neutral support messages |
| `pii` | Name + email + phone combinations, customer addresses |
| `financial` | Salary amounts, bank account numbers, IFSC codes, PAN |
| `credentials` | API keys, passwords, DB connection strings, JWT tokens |
| `hr_medical` | Medical diagnoses, harassment complaints, disciplinary actions |
| `govt_id` | PAN numbers, Aadhaar numbers, GSTIN |

## File Format (JSONL)
```json
{
  "id": 0,
  "text": "...",
  "label": 0,
  "sensitivity_type": "none",
  "data_shape": "table_row",
  "source": "product"
}
```

## Limitations
- Text is template-based, not fully natural language — fine for classifier training but not for NLG tasks
- No cross-contamination cases (e.g., a record that is 70% sensitive) — can be added in v2
- Indian names/numbers only — extend Faker locale for multilingual support
