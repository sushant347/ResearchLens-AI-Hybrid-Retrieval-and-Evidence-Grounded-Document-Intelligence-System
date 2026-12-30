# Real-model run for Week 4. Run from the repository root; needs internet on first use.
$ErrorActionPreference = 'Stop'
$python = '.\.venv\Scripts\python.exe'
$env:HF_HOME = Join-Path (Get-Location) '.cache/huggingface'
function Step { & $python @args; if ($LASTEXITCODE) { throw "Failed: $args" } }

Step -m pip install -r requirements-week04-lock.txt
Step -m pip check
Step -m pytest -q
Step data/eval/fetch_corpus.py
Step data/eval/prepare_week02.py
Step -X utf8 evaluate_v3.py --data artifacts/week02/corpus --tune --experiments --db artifacts/week03/qdrant --out artifacts/week04/week3-baseline.json
$selected = 'configs/week04_stabilized_selection.json'
Step -X utf8 evaluate_v4.py --split dev --config $selected --output artifacts/week04/live-dev.json
Step -X utf8 evaluate_v4.py --split test --config $selected --output artifacts/week04/live-test.json
Step -X utf8 evaluate_v4.py --split test --benchmark data/eval/week04_paraphrase.json --config $selected --output artifacts/week04/live-paraphrase.json
Step -X utf8 evaluate_v4.py --split test --data data/week04_confirmatory --benchmark data/eval/week04_confirmatory.json --config $selected --output artifacts/week04/live-confirmatory.json
Step -X utf8 app_v4.py --data artifacts/week02/corpus --profile experimental --rerank --trace --question "What is the price of the Quartz shelf?"
