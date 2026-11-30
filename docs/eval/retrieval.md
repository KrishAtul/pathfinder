# Retrieval evaluation

Run 2026-12-01 on 41 questions (`tests/eval/questions.json`) against 74 records. Each system is scored on the records it sends: 8 per question, except that the current app sends a field's whole programme list (up to 16) for questions that compare programmes. Recall is out of min(records sent, relevant records). No LLM is involved: this measures only which records reach the prompt. Regenerate with `python scripts/eval_retrieval.py --write`.

## Overall

| System | Hit | Recall | MRR | Records sent (avg) | ms / question |
|---|---|---|---|---|---|
| embeddings | 100% | 97% | 1.00 | 8.0 | 4.3 |
| previous app (embeddings + fill) | 100% | 96% | 1.00 | 8.0 | 2.7 |
| keyword (BM25) | 100% | 82% | 0.80 | 8.0 | 0.1 |
| hybrid (BM25 + embeddings) | 100% | 92% | 0.99 | 8.0 | 2.9 |
| rule filter | 83% | 78% | 0.67 | 5.7 | 0.1 |
| app now (embeddings + country-aware fill + comparisons) | 100% | 100% | 1.00 | 8.5 | 3.5 |

## Recall by question type

| Category (questions) | embeddings | previous app (embeddings + fill) | keyword (BM25) | hybrid (BM25 + embeddings) | rule filter | app now (embeddings + country-aware fill + comparisons) |
|---|---|---|---|---|---|---|
| field overview (7) | 100% | 100% | 100% | 100% | 100% | 100% |
| job vs study (6) | 94% | 94% | 100% | 100% | 100% | 100% |
| field + country (10) | 100% | 92% | 85% | 98% | 96% | 100% |
| named university (6) | 100% | 96% | 100% | 100% | 100% | 100% |
| paraphrase (7) | 92% | 100% | 50% | 68% | 0% | 100% |
| comparison (5) | 95% | 95% | 52% | 85% | 70% | 100% |

## Where the current app still falls short (0 of 41 questions below 100% recall)

| Q | Question | Recall | Relevant records not retrieved | Retrieved instead (first 3) |
|---|---|---|---|---|

