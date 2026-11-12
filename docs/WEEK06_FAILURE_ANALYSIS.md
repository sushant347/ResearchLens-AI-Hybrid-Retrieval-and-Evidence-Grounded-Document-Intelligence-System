# Week 6 historical triage

All 32 labelled cases matched the cleaned source after whitespace normalization and byte-hash checks. Every listed source is available in the replay. Source checking here is mechanical. Independent validation of the labels remains pending.

Top three means every labelled phrase was retrieved. The other columns show Week 5 recovery acceptance on retrieved chunks, all matching chunks, up to 500 characters around each gold phrase, and only the phrase. A phrase alone often omits the subject. The diagnostic column describes the first observed or likely obstacle and can hide downstream failures.

| Case | Top three | Retrieved | Oracle | Restored | Phrase | Diagnostic |
|---|---|---|---|---|---|---|
| w4-greenhouse-02 | yes | no | no | no | no | Binding across adjacent quantities |
| w4h-01 | yes | yes | yes | yes | no | Covered |
| w4h-02 | yes | yes | yes | yes | no | Covered |
| w4h-03 | yes | no | no | no | no | Span confidence for indirect cost |
| w4h-04 | yes | no | no | no | no | Frequency span confidence |
| w4h-05 | yes | no | no | no | no | Action and subject binding |
| w4h-06 | yes | yes | yes | yes | no | Covered |
| w4h-07 | no | no | yes | yes | no | Retrieval of trainee synonym |
| w4h-08 | yes | yes | yes | yes | no | Covered |
| w4h-09 | yes | yes | yes | yes | no | Covered |
| w4h-10 | yes | yes | yes | yes | no | Covered |
| c10 | yes | no | no | no | no | QA margin below six |
| q11 | yes | no | no | no | no | Span confidence |
| q12 | yes | no | no | no | no | Selection relation and span confidence |
| q13 | yes | no | no | no | no | Table row and column scope |
| q14 | no | no | no | no | no | Retrieval then section scope |
| q15 | yes | no | no | no | no | Section and operator binding |
| q16 | yes | no | no | no | no | Transposed table headers |
| q17 | yes | no | no | no | no | Two required properties |
| q18 | no | no | no | no | no | Retrieval then multi-level headers |
| q19 | yes | no | no | no | no | Paired section values |
| q20 | yes | no | no | no | no | Verbal number and unit |
| q21 | yes | no | no | no | no | Implicit mathematical relation |
| q22 | yes | no | no | no | no | Definition and span confidence |
| q23 | yes | no | no | no | no | Implicit exclusion |
| q24 | no | no | no | no | no | Retrieval then cross-document join |
| q25 | no | no | no | no | no | Retrieval then versioned comparison |
| q26 | yes | no | no | no | no | Multi-clause support |
| q27 | no | no | no | no | no | Retrieval then two independently scoped units |
| q32 | yes | yes | yes | yes | no | Covered |
| q33 | yes | no | no | no | no | Layout and entity binding |
| q35 | yes | no | no | no | no | OCR subject binding |

Five historical and one paraphrase retrieval miss require retrieval work. The highest-priority safety issue is a wrong row or scope producing a plausible number. Join only fully identified operands. For coverage prioritize multi-evidence reasoning, then typed values and relation checks. Extra surrounding text alone left the two oracle counts at 1/20 and 7/10.
