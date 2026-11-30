# Retrieval evaluation

Run 2026-12-01 on 10 questions (`tests/eval/holdout.json`) against 74 records. Each system is scored on the records it sends: 8 per question, except that the current app sends a field's whole programme list (up to 16) for questions that compare programmes. Recall is out of min(records sent, relevant records). No LLM is involved: this measures only which records reach the prompt. Regenerate with `python scripts/eval_retrieval.py --write`.

## Overall

| System | Hit | Recall | MRR | Records sent (avg) | ms / question |
|---|---|---|---|---|---|
| embeddings | 100% | 88% | 0.79 | 8.0 | 187.1 |
| previous app (embeddings + fill) | 100% | 86% | 0.79 | 8.0 | 193.3 |
| keyword (BM25) | 90% | 77% | 0.75 | 8.0 | 0.1 |
| hybrid (BM25 + embeddings) | 100% | 86% | 0.73 | 8.0 | 224.2 |
| rule filter | 80% | 80% | 0.68 | 5.6 | 0.1 |
| app now (hybrid + country-aware fill + comparisons) | 100% | 97% | 0.82 | 7.3 | 188.4 |

## Recall by question type

| Category (questions) | embeddings | previous app (embeddings + fill) | keyword (BM25) | hybrid (BM25 + embeddings) | rule filter | app now (hybrid + country-aware fill + comparisons) |
|---|---|---|---|---|---|---|
| field + country (3) | 83% | 83% | 100% | 92% | 100% | 100% |
| named university (2) | 100% | 62% | 100% | 100% | 100% | 100% |
| job vs study (1) | 100% | 100% | 100% | 100% | 100% | 100% |
| field overview (1) | 100% | 100% | 0% | 100% | 100% | 100% |
| paraphrase (2) | 83% | 100% | 33% | 50% | 0% | 83% |
| comparison (1) | 60% | 80% | 100% | 80% | 100% | 100% |

## Where the current app still falls short (1 of 10 questions below 100% recall)

| Q | Question | Recall | Relevant records not retrieved | Retrieved instead (first 3) |
|---|---|---|---|---|
| h8 | I want to keep companies safe from data breaches. | 67% | path:security-analyst | path:data-analyst-to-scientist, field:data-science, path:data-scientist-ms |
