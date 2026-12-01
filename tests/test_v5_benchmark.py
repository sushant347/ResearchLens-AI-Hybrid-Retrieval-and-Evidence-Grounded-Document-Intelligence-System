from rag.v5.baseline import digest, read
from rag.v2.documents import load_corpus
from pathlib import Path


def test_frozen_inputs():
    families, questions, documents = set(), set(), set()
    for split, files in read("data/eval/week05_manifest.json").items():
        for name, sha in files.items():
            assert digest(name) == sha
        benchmark, source, *_ = files
        pages = {p.source:p.text for p in load_corpus(Path(source).parent, False)[0]}
        assert not documents.intersection(pages.values())
        documents.update(pages.values())
        rows = read(benchmark)
        assert len(rows) == (60 if split == "dev" else 120)
        assert len({r["id"] for r in rows}) == len(rows)
        assert sum(r["answerable"] for r in rows) == len(rows)//2
        assert not families.intersection(r["family"] for r in rows)
        families.update(r["family"] for r in rows)
        for r in rows:
            assert r["split"] == split and r["question"] not in questions
            questions.add(r["question"])
            assert bool(r["required_evidence"]) == r["answerable"] == bool(r["expected_answer"])
            assert bool(r["unsupported_reason"]) != r["answerable"]
            for g in r["required_evidence"]:
                assert g["phrase"] in pages[g["source"]]
