# Retrieval evaluation

Run 2026-11-30 on 40 questions (`tests/eval/questions.json`) against 74 records; top 8 per question, as in the app. No LLM is involved: this measures only which records reach the prompt. Regenerate with `python scripts/eval_retrieval.py --write`.

## Overall

| System | Hit@8 | Recall@8 | MRR | ms / question |
|---|---|---|---|---|
| embeddings | 100% | 84% | 0.82 | 205.9 |
| embeddings + fill (app) | 100% | 87% | 0.82 | 254.3 |
| keyword (BM25) | 100% | 81% | 0.79 | 0.1 |
| hybrid (BM25 + embeddings) | 100% | 85% | 0.88 | 252.9 |
| rule filter | 82% | 78% | 0.66 | 0.1 |

## Recall by question type

| Category (questions) | embeddings | embeddings + fill (app) | keyword (BM25) | hybrid (BM25 + embeddings) | rule filter |
|---|---|---|---|---|---|
| field overview (6) | 100% | 100% | 100% | 100% | 100% |
| job vs study (6) | 100% | 100% | 100% | 100% | 100% |
| field + country (10) | 90% | 84% | 85% | 96% | 96% |
| named university (6) | 92% | 92% | 100% | 100% | 100% |
| paraphrase (7) | 63% | 81% | 48% | 50% | 0% |
| comparison (5) | 55% | 68% | 52% | 60% | 70% |

## Where the app's retrieval falls short (14 of 40 questions below 100% recall)

| Q | Question | Recall | Relevant records not retrieved | Retrieved instead (first 3) |
|---|---|---|---|---|
| x7 | Where can I study robots and smart devices? | 25% | program:dcu-meng-ece, program:dcu-msc-ect, program:iiith-mtech-vlsi, program:iitb-mtech-es … | path:ai-research-scientist, path:embedded-systems-ms, field:ai-ml |
| c1 | Which cybersecurity master's programmes are there in Germany? | 50% | program:tum-msc-informatics | path:security-specialist-ms, program:kth-msc-cyber, program:galway-msc-cs-cyber |
| u1 | What master's programmes does KTH offer? | 50% | program:kth-msc-cyber, program:kth-msc-embedded | program:tum-msc-informatics, program:tum-msc-ai-in-society, program:tuda-msc-aiml |
| c10 | Computer science M.Tech at the IITs | 60% | program:iith-mtech-cse, program:iitm-mtech-cse | program:iitd-mtech-iec, program:iitd-mtech-minds, program:iitb-mtech-ics |
| a1 | Which cybersecurity master's has the earliest deadline? | 62% | program:dcu-msc-computing, program:dcu-msc-ect, program:iiith-mtech-csis, program:tuda-msc-itsec … | path:security-specialist-ms, field:cybersecurity, path:security-analyst |
| a2 | Which software engineering master's is cheapest? | 62% | program:chalmers-msc-cs, program:dcu-msc-computing, program:iiith-mtech-cse, program:iitb-mtech-cse … | path:software-engineer-ms-abroad, field:software-engineering, path:software-engineer-graduate |
| a5 | Which embedded systems master's is the shortest? | 62% | program:dcu-meng-ece, program:dcu-msc-ect, program:iiith-mtech-vlsi, program:iitb-mtech-es … | path:embedded-systems-ms, field:iot-embedded, path:embedded-engineer |
| x4 | I want to build apps and websites for a living. | 67% | path:software-engineer-ms-abroad | field:cloud-devops, path:embedded-engineer, path:sysadmin-to-cloud-engineer |
| c2 | AI master's programmes in Sweden | 75% | program:uu-msc-ds-mls | program:tum-msc-ai-in-society, program:ul-msc-aiml, field:ai-ml |
| x6 | I want to teach computers to recognise images and understand language. | 75% | field:ai-ml, path:ai-research-scientist, path:ml-engineer, program:dcu-msc-baai … | program:kit-msc-cs, program:chalmers-msc-cs |
| a3 | Compare tuition for AI master's in Sweden and Ireland. | 75% | program:dcu-msc-baai, program:dcu-msc-computing, program:uu-msc-ds-mls | program:tum-msc-ai-in-society, program:iitd-mtech-minds |
| a4 | Which data science programmes accept IELTS 6.5? | 75% | program:dcu-msc-baai, program:dcu-msc-computing, program:iitb-msc-asi, program:iitd-mtech-minds … | program:galway-msc-cs-ai, program:kth-msc-ml |
| c8 | VLSI and chip design M.Tech programmes in India | 80% | program:iitb-mtech-es | program:iitd-mtech-cse, program:iitd-mtech-minds, program:iitm-mtech-cse |
| c9 | Machine learning master's in Ireland | 80% | program:dcu-msc-baai | program:kth-msc-ml, program:lu-ml-systems-control, program:tum-msc-ai-in-society |
