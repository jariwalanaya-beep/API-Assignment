# Phase 1 Dataset — Methodology

## Generation Method
Synthetic data generated programmatically using Python + Faker (en_IN locale) with a fixed seed (42) for reproducibility. No external API calls required. A post-generation noise-injection pass and a set of "hard case" generator functions (see below) were added on top of the base templates to make the data closer to what a classifier would see in production, rather than uniformly clean template output.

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

## Real-World Noise Injection
35% of records (`NOISE_RATE` in `generate_dataset.py`) have 1-3 randomly-sampled text corruptions applied, uniformly across labels and data shapes in a single post-pass — so "messy" carries no label signal on its own:
- **Typos** — random character drop/swap/keyboard-neighbor-substitution/doubling (alpha characters only)
- **Case mangling** — whole text lower/upper/random-word-case
- **Whitespace irregularities** — inconsistent comma spacing, stray double-spaces, trailing whitespace
- **Abbreviations** — "phone"→"ph/mob/contact no", "email"→"mail/e-mail", "salary"→"sal/pay", "employee"→"emp", "customer"→"cust/cx", "address"→"addr", "account"→"a/c/acct"

`typo()` deliberately skips digits, so PAN/Aadhaar/phone/IFSC/salary numbers are never corrupted by noise — this is what keeps every label 100% correct even after noising (no intentional label noise was introduced; see project discussion).

Known side-effect: noise runs on `json_doc`-shape text too. Case-mangling can turn `true`/`null` into `TRUE`/`NULL`, technically invalid JSON. Left as-is since `train.py` treats `text` as an opaque string (never re-parsed as JSON) and mangled copy-pasted logs are realistic.

## Hard Cases / Adversarial Examples
Plain template generation let a classifier shortcut to "any phone/email present = sensitive," since every sensitive table-row example bundled a full PII combo and every safe example was unambiguous. Seven generator functions address this — no new `sensitivity_type` values, these are harder instances of the existing taxonomy:

**Near-miss negatives** (label=0 — look like they might contain PII/contact info, but don't; ~30% of the not-sensitive pool):
- `text_business_contact_safe` / `row_store_contact_safe` / `doc_support_ticket_business_safe` — public store helplines and support inboxes, no personal identity attached
- `text_near_miss_numeric_safe` — order/invoice/SKU/tracking/batch codes that are alphanumeric and "ID-shaped" but not PAN/Aadhaar/IFSC/personal

**Hard positives** (label=1 — subtle, partial, or buried sensitive data; ~26% of the sensitive pool):
- `row_customer_partial_sensitive` — only 1-2 PII fields instead of the full name+email+phone+address+govt_id combo
- `text_redacted_pii` — partially masked but still-exposed data (`98xxxxxx10`, `ABCDE****F`, `Card ending 4521`)
- `text_pii_buried_in_neutral` — one PII detail dropped into an otherwise mundane operational sentence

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
- ~35% of records carry injected typo/case/whitespace/abbreviation noise; text remains template-generated at its core, not organic free-form writing
- Labeling remains strictly binary per record — a record with one buried PII detail in an otherwise-neutral message (`text_pii_buried_in_neutral`) is still fully label=1, not scored on a spectrum; span-level/confidence-weighted labeling is out of scope
- Near-miss negatives are hand-crafted around a small set of known patterns (public helplines, order/invoice/SKU codes) — doesn't exhaustively cover every non-PII numeric pattern a production system might see
- Indian names/numbers only — extend Faker locale for multilingual support
- `audit_log` timestamps (`fake.iso8601()`) sample against wall-clock "now," so re-running generation produces slightly different timestamp values run-to-run despite the fixed seed — everything else is byte-reproducible
