"""Convert the Week 2 frozen split to the v4 schema, with Week 3 fusion settings."""
import json
from pathlib import Path

out = Path('artifacts/week04')
out.mkdir(parents=True, exist_ok=True)
cases = json.loads(Path('data/eval/week02.json').read_text(encoding='utf-8'))
for case in cases:
    case['required_evidence'] = case.pop('gold')
    case['answerable'] = bool(case['required_evidence'])
(out / 'frozen.json').write_text(json.dumps(cases), encoding='utf-8')
config = json.loads(Path('configs/week04_experimental.json').read_text(encoding='utf-8'))
config.update(depth=10, constant=10, sparse_weight=.5)
(out / 'frozen-config.json').write_text(json.dumps(config))
