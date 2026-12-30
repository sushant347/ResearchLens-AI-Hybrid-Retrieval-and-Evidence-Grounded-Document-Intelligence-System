import json
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

import pytest

from audit_week08 import currency_audit
from evaluate_v8 import CONFIG, GRID
from rag.v5.baseline import digest, read
from rag.v8.metrics import choose


def test_normalization_requires_cited_unit_and_complete_slots():
    case = {"expected_answer": ["A", "12"]}
    pred = {
        "answer": "A | 12 dollars",
        "coverage": True,
        "evidence": [{"text": "A paid 12 dollars"}],
    }
    assert currency_audit(case, pred)
    assert not currency_audit(case, {**pred, "evidence": [{"text": "A paid 12"}]})
    assert not currency_audit(case, {**pred, "answer": "A"})
    assert not currency_audit(case, {**pred, "coverage": False})


def test_no_safe_candidate():
    rows = [{"answerable": False, "E5-3": {"accepted": True}}]
    with pytest.raises(ValueError, match="No eligible"):
        choose(rows, ["E5-3"])


def test_paired_fixtures():
    manifest = read("data/eval/week08_dev_manifest.json")
    for file, h in manifest["files"].items():
        assert digest(file) == h
    cases = read("data/eval/week08_dev.json")
    assert len(cases) == len({c["id"] for c in cases}) == 60
    assert len({c["category"] for c in cases}) == 10
    for yes, no in zip(cases[::2], cases[1::2], strict=True):
        assert (
            yes["family"] == no["family"] and yes["answerable"] and not no["answerable"]
        )
        assert yes["required_evidence"] and not no["required_evidence"]
        assert yes["question"] != no["question"] or yes["filters"] != no["filters"]


def test_frozen_results():
    cfg = read(CONFIG)
    for name, h in cfg["files"].items():
        if len(name.split("/")[0]) != 40:
            assert (
                sha256(Path(name).read_text(encoding="utf8").encode()).hexdigest() == h
            )
    with ZipFile("docs/week08_runs.zip") as z:
        hashes = json.loads(z.read("manifest.json"))
        assert set(z.namelist()) == set(hashes) | {"manifest.json"}
        for name, h in hashes.items():
            assert sha256(z.read(name)).hexdigest() == h
        assert hashes["dev/dev.json"] == cfg["development"]
        assert json.loads(z.read("dev/selection.json")) == cfg
        assert (
            choose(json.loads(z.read("dev/dev.json"))["rows"], GRID) == cfg["selected"]
        )
        runs = [
            json.loads(z.read(name))
            for name in hashes
            if name.startswith("regression/")
        ]
        assert len(runs) == 7 and sum(len(r["rows"]) for r in runs) == 353
        assert all(r["metadata"]["files"] == cfg["files"] for r in runs)
        assert (
            z.read("review/decisions.csv").decode().splitlines()
            == Path("docs/week08_decisions.csv").read_text().splitlines()
        )
