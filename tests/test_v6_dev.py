from pathlib import Path

from rag.v2.documents import load_corpus
from rag.v5.baseline import digest, read


def test_development_inputs():
    pages = {p.source: p.text for p in load_corpus(Path("data/week06_dev"))[0]}
    for path, expected in read("data/eval/week06_dev_manifest.json").items():
        assert digest(path) == expected
    cases = read("data/eval/week06_dev.json")
    assert len({c["question"] for c in cases}) == len(cases) == 80
    assert sum(c["answerable"] for c in cases) == 40
    for case in cases:
        assert case["answerable"] == bool(case["required_evidence"])
        for label in case["required_evidence"]:
            assert label["phrase"] in pages[label["source"]]
