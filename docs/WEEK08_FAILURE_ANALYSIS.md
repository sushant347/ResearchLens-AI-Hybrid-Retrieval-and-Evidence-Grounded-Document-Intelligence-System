# Why the verifier failed to generalize

[All 353 decisions](week08_decisions.csv) · [Reader and oracle traces](week08_runs.zip)

## Where the answers were lost

BM25 retrieved all required evidence for 184/190 supported questions. The grammar could represent only 5/190 supported and 18/163 unsupported requests. It recognized no historical requests and just one supported paraphrase. Both readers ran only after parsing. Consequently most abstentions happened before any candidate could be proposed. Of 130 supported rows with short-answer labels, the first, second and combined pools each matched the literal answer on 2/130 including skipped rows. No human-reviewed candidate recall exists. The selected gate rejected every row, losing all 165 original control acceptances.

The supported rejection codes were RELATION_MISMATCH (165), MISSING_SLOT (16), CONTRADICTED (6), SUBJECT_MISMATCH (2) and TYPE_MISMATCH (1). RELATION_MISMATCH also covers unrecognized grammar. These are program decisions. In particular a contradiction flag may reflect a nearby negation rather than an actual contradiction. The CSV's parsed column distinguishes routing from later checks. The parser and line-level proof rules strongly favor the authored sentence forms, and do not implement general semantic entailment or arithmetic. Unknown sections, OCR and complex table paths are conservative exclusions. Conflict checks are limited to the retrieved passages.

## Week 7 unsafe decisions

The rejected follow-up accepted 22 unsupported requests. Twelve returned colors for height. Eight selected one duration despite conflicting inspection logs. One used a watering schedule for volume and one used the wrong entity's manager. The audit column lists each affected ID. The new gate rejected every one, alongside all supported controls. This gives no evidence of useful discrimination.

## Historical and paraphrase audit

All 20 historical answers had matching text in source chunks. The normal top three contained all required evidence on 15. Each of the 17 previously missed rows had primary reader proposals, which establishes availability only. The primary, second, oracle_primary and oracle_second columns give counts, with a dash indicating no run. No independently verified short-answer labels exist here. Phrase matches do not prove correct spans.

| Prior failure | Cases |
|---|---|
| Agreement or compatibility failed | q11, q14, q19, q20, q22, q26, q33, q35 |
| Routing excluded a two-item request | q17, q21 |
| Figure, comparison or versus exclusion | q18, q25, q27 |
| Relation or scope rejection | q12, q23, q24 |
| Accepted without required evidence | q15 |

q15 remains insufficient even though a span was returned. The new candidate also lost q13, q16 and q32. For paraphrases, top-three evidence was complete on 9/10 versus 10/10 with reference chunks. The old readers gained one cited success each with oracle input. Week 8 remained at zero. Retrieval expansion would leave the main interpretation problem unresolved.

## Currency review

The original strict metric remains 44/60 on Week 5. Twelve single values and four multipart values included “dollars” after the reference number. The slotwise audit checked each value against a cited string with complete evidence, preserving other fields in order. All 16 satisfy this formatting diagnostic. No reviewer adjudicated them. The raw labels and strict scores remain unchanged. The audit is separate from the frozen runner's single-value diagnostic.
