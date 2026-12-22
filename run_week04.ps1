# Real-model run for Week 4. Run from the repository root; needs internet on first use.
$ErrorActionPreference = 'Stop'
$python = '.\.venv\Scripts\python.exe'
$env:HF_HOME = Join-Path (Get-Location) '.cache/huggingface'
function Step { & $python @args; if ($LASTEXITCODE) { throw "Failed: $args" } }

Step -m pip install -r requirements-week04.txt
@('--extra-index-url https://download.pytorch.org/whl/cpu') + (& $python -m pip freeze) | Set-Content requirements-week04-lock.txt
Step -m pytest -q
Step data/eval/fetch_corpus.py
Step data/eval/prepare_week02.py
Step -X utf8 evaluate_v3.py --data artifacts/week02/corpus --tune --experiments --db artifacts/week03/qdrant --out artifacts/week04/week3-baseline.json
Step -X utf8 evaluate_v4.py --split dev --tune --freeze --output artifacts/week04/live-dev.json
Step -X utf8 evaluate_v4.py --split test --output artifacts/week04/live-test.json
Step -X utf8 evaluate_v4.py --split test --benchmark data/eval/week04_paraphrase.json --output artifacts/week04/live-paraphrase.json
Step -X utf8 app_v4.py --data artifacts/week02/corpus --rerank --trace --question "What is the price of the Quartz shelf?"
