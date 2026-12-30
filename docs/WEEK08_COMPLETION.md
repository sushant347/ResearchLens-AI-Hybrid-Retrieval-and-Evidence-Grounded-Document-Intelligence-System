# Week 8 completion · December 30, 2026

**Extractive QA remains NO-GO. Retain the stable ranked passage search.** The new verifier achieved 30/30 supported answers and 0/30 unsupported accepts on implementation-authored development pairs. It then abstained on every one of the 353 exposed comparison questions. This failed the historical and paraphrase targets, including with reference passages. The zero unsupported count cannot justify promotion.

[Results and uncertainty](WEEK08_RESULTS.md) · [Failure analysis](WEEK08_FAILURE_ANALYSIS.md) · [Decision CSV](week08_decisions.csv) · [20 archived files and checksums](week08_runs.zip) · [Search guide](STABLE_DEMO_GUIDE.md)

## Delivered

- Confirmed matching trees for d78c5d4 and 29fb2f5 and verified the d39f343 ancestor. Replayed both frozen readers across seven suites. Verified 36 original and 12 follow-up archive hashes. Six Week 4 files had Windows newline drift. The corrected LF replay matched prior source hashes and all three archived verdicts per question. The archive retains both runs.
- Added 60 paired development questions over ten families, three formats and ten contrast types. The cases are development fixtures, with no independent author or review.
- Added [typed queries](../rag/v8/proposition.py), [candidate discovery](../rag/v8/candidate_pool.py), [clause and cell checks](../rag/v8/support.py) and [multipart verification](../rag/v8/verifier.py). The runner reuses Week 7 retrieval, structural indexing and pinned readers. Reader agreement alone cannot approve an answer.
- Applied the [selection rule](WEEK08_PROTOCOL.md) to six configurations. Froze E5 margin 3 at 808a5a2 on implementation d853173. [Frozen inputs](../configs/week08_frozen.json) include source, protocol, dependency lock, tokenizer and weight hashes. No candidate changes followed exposed regression.
- Audited 22 unsafe answers, 17 historical misses and 16 currency differences. The new grammar parsed just five supported regression requests. Search found all evidence for 184/190 supported questions.
- Baseline 196 tests passed in 29.23 seconds. Final 214 tests passed in 24.97 seconds with real model checks enabled. Dependencies passed. Ruff flagged one style alias in the frozen support module, re.I instead of re.IGNORECASE. The frozen implementation is unchanged.
- The stable smoke test returned lumen.txt first. The experimental smoke test cited Ivo Park in quartz.txt, page 1, cleaned offsets 66–74 for the revision 2 question. Both were development examples.

## Unresolved decisions

**Independent validation is blocked.** The [status record](../data/eval/week08_external_status.json) has no custodian, reviewer, adjudicator or confirmed deadlines. Zero of 303 exposed reviews are signed. No protected questions were accessed. The owner should arrange independent review and private custody per the [handoff](WEEK07_HANDOFF.md). Its runner is for Week 7 only. Do not spend a private evaluation on this failed candidate. Pause promotion and further template tuning until independent evidence is available.

**Live generation is blocked.** No Ollama executable was found on PATH and neither localhost address accepted connections on port 11434. No generated claims, citations or live fallback were scored.

## Reproduction

Complete the [Week 7 model setup](WEEK07_READER_REPLAY.md) first, including HF_HOME and OCR settings. Use the committed corpus and a fresh output root. Rebuilding the fixtures can change container hashes. The development control helper writes dev.json with a rows field. The archive retains the original development control rows directly in dev-control/controls.json.

```powershell
$python = '.\.venv\Scripts\python.exe'
$env:HF_HUB_OFFLINE = '1'
$env:WEEK05_REAL = '1'
$env:OMP_NUM_THREADS = '4'
$run = 'artifacts/week08/repeat'
& $python -m pytest -q
& $python -m pip check
& $python -X utf8 evaluate_consensus.py regression --output "$run/baseline"
& $python -X utf8 week08_controls.py dev "$run/dev-control"
& $python -X utf8 evaluate_v8.py dev --output "$run/dev"
& $python -X utf8 evaluate_v8.py regression --output "$run/regression"
& $python -X utf8 audit_week08.py $run "$run/review"
& $python -X utf8 evaluate_v8.py ask --data data/week08_dev --question "Who manages the Quartz pump in revision 2?"
& $python -X utf8 app_v4.py --profile stable --data data/week08_dev --question "Who owns the Lumen relay?"
```

Development writes a separate selection and can break timing ties differently. Regression always uses the committed freeze. The archive's lf-replay/exposed.json supersedes baseline/exposed.json for byte-identical control comparisons.
