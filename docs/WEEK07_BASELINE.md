# Week 7 baseline

Started at 29050c7 on the Week 6 structural branch. All 19 archived JSON checksums verified. [Week 6 audit](WEEK06_FAILURE_ANALYSIS.md) compared the actual pages, restored neighborhoods, gold chunks, retrieval and isolated label phrases. All 32 labelled examples were found in the cleaned pages.

| Set | Supported coverage | Oracle | Rejected supported | Insufficient coverage accepted | Unsupported accepted |
|---|---:|---:|---:|---:|---:|
| Historical, audited PDF separators | 3/20 | 3/20 | 17/20 | 0/20 | 0/3 |
| Paraphrase | 6/10 | 7/10 | 4/10 | 0/10 | 0/6 |
| Week 5 exposed | 60/60 | 60/60 | 0/60 | 0/60 | 0/60 |

The historical raw score was 2/20. The archived historical-scores.json restores q16 by removing display separators from the header. The archived legacy-scores.json gives 44/60 strict short-answer matches, with 16 disagreements over the currency suffix including four multipart answers. Keep original labels, preserve units and refer these to human adjudication. Coverage alone cannot establish short-answer correctness.

## First unresolved stage

- Retrieval missed q14, q18, q24, q25, q27 and w4h-07. Gold chunks recover the trainee case. The others still require section, header or multi-source resolution.
- Span or no-answer confidence limited q11, q12, q20, q22, w4h-03 and w4h-04. The tray weight case c10 also falls below the margin.
- Binding and implicit scope limited q15, q21, q23, q35, w4h-05 and the adjacent drip quantities in w4-greenhouse-02.
- Multiple required facts blocked q17, q19 and q26. Layout and entity alignment blocked q33.
- q13, q16 and q32 were covered. No historical result has independent sign-off.
