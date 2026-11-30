# Retrieval evaluation

Run 2026-12-01 on 41 questions (`tests/eval/questions.json`) against 74 records. Each system is scored on the records it sends: 8 per question, except that the current app sends a field's whole programme list (up to 16) for questions that compare programmes. Recall is out of min(records sent, relevant records). No LLM is involved: this measures only which records reach the prompt. Regenerate with `python scripts/eval_retrieval.py --write`.

## Overall

| System | Hit | Recall | MRR | Records sent (avg) | ms / question |
|---|---|---|---|---|---|
| embeddings | 100% | 84% | 0.80 | 8.0 | 193.8 |
| previous app (embeddings + fill) | 100% | 87% | 0.80 | 8.0 | 197.2 |
| keyword (BM25) | 100% | 82% | 0.80 | 8.0 | 0.1 |
| hybrid (BM25 + embeddings) | 100% | 85% | 0.87 | 8.0 | 174.1 |
| rule filter | 83% | 78% | 0.67 | 5.7 | 0.1 |
| app now (hybrid + country-aware fill + comparisons) | 100% | 97% | 0.92 | 8.5 | 185.3 |

## Recall by question type

| Category (questions) | embeddings | previous app (embeddings + fill) | keyword (BM25) | hybrid (BM25 + embeddings) | rule filter | app now (hybrid + country-aware fill + comparisons) |
|---|---|---|---|---|---|---|
| field overview (7) | 100% | 100% | 100% | 100% | 100% | 100% |
| job vs study (6) | 100% | 100% | 100% | 100% | 100% | 100% |
| field + country (10) | 90% | 84% | 85% | 96% | 96% | 98% |
| named university (6) | 92% | 92% | 100% | 100% | 100% | 100% |
| paraphrase (7) | 60% | 79% | 50% | 48% | 0% | 85% |
| comparison (5) | 55% | 68% | 52% | 60% | 70% | 100% |

## Where the current app still falls short (4 of 41 questions below 100% recall)

| Q | Question | Recall | Relevant records not retrieved | Retrieved instead (first 3) |
|---|---|---|---|---|
| x7 | Where can I study robots and smart devices? | 38% | program:dcu-msc-ect, program:iiith-mtech-vlsi, program:iitb-mtech-es, program:iitb-mtech-ics … | field:ai-ml, path:embedded-engineer, program:ul-msc-aiml |
| x4 | I want to build apps and websites for a living. | 67% | path:software-engineer-ms-abroad | field:cloud-devops, field:iot-embedded, path:embedded-engineer |
| c10 | Computer science M.Tech at the IITs | 80% | program:iith-mtech-cse | program:iitd-mtech-iec, program:iitd-mtech-minds, program:iitb-mtech-ics |
| x1 | I like protecting networks from hackers. What could I study? | 88% | program:dcu-msc-computing, program:dcu-msc-ect, program:iith-mtech-nis, program:kth-msc-cyber … | field:cloud-devops |
