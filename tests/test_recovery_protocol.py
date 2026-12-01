from evaluate_recovery import DEV, LABELS, selected
from rag.v2.documents import load_corpus
from rag.v5.baseline import read


def test_recovery_development_labels():
    rows = read(LABELS)
    pages = {page.source:page.text for page in load_corpus(DEV, False)[0]}
    assert len({row["question"] for row in rows}) == len(rows) == 30
    assert sum(row["answerable"] for row in rows) == 15
    for row in rows:
        assert row["split"] == "dev"
        assert row["answerable"] == bool(row["required_evidence"])
        assert row["answerable"] != bool(row["unsupported_reason"])
        for label in row["required_evidence"]:
            assert label["phrase"] in pages[label["source"]]


def test_recovery_freeze():
    assert selected()["margin"] == 6
