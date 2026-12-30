# Week 5 baseline at b153b89

124 tests passed in 10.11 seconds. Dependency check passed. Run python -m rag.v5.baseline with the offline environment in the completion report. The replay uses BM25 depth ten, top three, stable cosine 0.375 and the Week 4 rule gate at 1. Gold-chunk oracle supplies every matching indexed chunk. Counts below measure all required spans.

| Exposed set | Complete retrieval | Rules grounded | Oracle grounded |
|---|---:|---:|---:|
| Original dev and test | 36/36 | 31/36 | 31/36 |
| Paraphrase | 9/10 | 1/10 | 1/10 |
| Historical | 15/20 | 1/20 | 1/20 |
| Previous confirmation | 12/12 | 11/12 | 11/12 |

All 45 unsupported cases were rejected by rules. No gold case lacked indexed coverage. Five historical and one paraphrase case missed at least one span in the top three. Among retrieved historical failures seven missed entity binding, five failed lexical coverage, one lacked the requested attribute and one failed a multipart check. Paraphrases had four attribute failures, two lexical misses, one entity miss and one incomplete response. Inspect modifier and alias handling before changing retrieval. The locker count illustrates a modifier between a number and noun. Keep separate probes for span selection, conflicting records, sign, unit, negation and unsupported acceptance. Per-query diagnostics and input hashes are in artifacts/week05/baseline. The oracle results point to verification as the primary bottleneck.
