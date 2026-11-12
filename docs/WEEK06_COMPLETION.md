# ResearchLens AI · Week 6 completion

**Extractive promotion is NO-GO. Live generation is BLOCKED.** The structural candidate passed the local development questions. Historical coverage and independent validation remain release blockers. The stable demonstration uses Week 4 BM25 with the 0.375 cosine gate.

[Measured results](WEEK06_RESULTS.md) · [Case-by-case failure analysis](WEEK06_FAILURE_ANALYSIS.md) · [Protocol and reviewer rubric](WEEK06_PROTOCOL.md) · [Review worksheet](week05/week06_review.csv)

## Delivered

- Verified recovery milestone bb6df2b and started from e1ccb6f. Reproduced all six exposed baselines in a new directory. Audited 32 cases using actual retrieval, gold chunks, restored neighborhoods, labelled fragments and source-hash checks.
- Added an experimental [structural index](../rag/v6/structure.py) with source hashes, page-relative offsets, section paths, row and column metadata, and [native PDF grid alignment](../rag/v6/pdf.py). DOCX uses logical page 1. Offsets refer to cleaned page text. Ambiguous rows are skipped or marked uncertain. The parser requires recoverable headers and does not infer missing headers across pages.
- Added [typed comparisons](../rag/v6/links.py) for up to two explicit operands. Both must be retrieved, compatible and uniquely scoped. The result records first minus second, input values and separate citations. Arbitrary reference chains, implicit joins and general conversions remain outside the supported grammar.
- Added [80 development cases](../data/eval/week06_dev.json) over eight synthetic sources in PDF, DOCX and TXT. Compared the flat gate, Week 5 verifiers, expanded context, typed checks, composition and oracle access. The [frozen profile](../configs/week06_frozen.json) records the model files, code hashes and development selection.
- Verified 158 tests before changes and 165 after changes. Both dependency checks passed. The stable CLI found the Rainbird nickel backup battery. The structural CLI calculated 12 C from 9 C and −3 C and cited both the DOCX and TXT rows.

## What remains

1. Obtain a separate custodian and two reviewers for disputed cases. The [custody record](../data/eval/week06_blind_manifest.json) is pending. No independent reviewer signed the 303-row worksheet and no blind questions were available. Human-level correctness and blind thresholds are unmeasured.
2. Recover multi-level headers, narrative definitions, implicit subjects and multi-section evidence. Extend coverage tests with independently written questions and heterogeneous layouts. Check every derived operand, sign, exclusion and scope at its source.
3. Evaluate generation separately once a working local Ollama service and pinned model are available. No executable or default local listener was found.
4. Keep the experimental profile opt-in until all gates in the protocol pass. Week 6 uses retrospective author dates November 9–12, 2026. Committer timestamps record actual work.

## Reproduce

Use the existing Week 4 environment and Week 5 cached models. Prepare the Week 2 corpus and frozen question conversion as documented in the [Week 5 report](WEEK05_COMPLETION.md). Run from the repository root. Use new directory names on repeated runs.

```powershell
$python = '.\.venv\Scripts\python.exe'
$env:HF_HOME = "$PWD/.cache/huggingface"
$env:HF_HUB_OFFLINE = '1'
$env:TESSDATA_PREFIX = "$PWD/.cache/week02/ocr-data"
$env:OMP_NUM_THREADS = '4'
$env:WEEK05_REAL = '1'
& $python -m pytest -q
& $python -m pip check
& $python -X utf8 -c "import evaluate_recovery as e,sys; e.OUT=e.Path('artifacts/week06/baseline'); e.OUT.mkdir(parents=True); sys.argv=['eval','replay']; e.main()"
& $python -X utf8 -m rag.v6.audit
& $python -X utf8 evaluate_v6.py dev --output artifacts/week06/development
& $python -X utf8 evaluate_v6.py regression --output artifacts/week06/regression
& $python -X utf8 score_week06.py artifacts/week06/regression/week05-6-0.json data/eval/week05_confirmatory.json artifacts/week06/legacy-scores.json
& $python -X utf8 score_week06.py artifacts/week06/regression/historical-6-0.json artifacts/week04/frozen.json artifacts/week06/historical-scores.json
& $python -X utf8 app_v6.py --data data/week06_dev --question "Compare the maximum temperature of BX-6 with the maximum temperature of KX-8" --trace
```

The independent custodian can run `evaluate_v6.py external --manifest private.json --output fresh_directory` after documenting review. The private manifest needs custodian, independently_reviewed, root, files (relative path to SHA-256), labels and labels_sha256. Use unique IDs, split test, question, family, category, answerable, expected_answer and required_evidence. Each label needs source, page and phrase. Use ordered answer strings separated by ` | ` for multipart cases. Keep the manifest, questions and responses with the custodian until adjudication.
