"""Contrast original retrieval, oracle, restored page context and labelled excerpts."""
from pathlib import Path
import re
from types import SimpleNamespace

from rag.v2.documents import load_corpus
from rag.v5.answerability import Answerability
from rag.v5.baseline import digest, read, references, save
from rag.v5.verifier import extract
from rag.recovery import recover

ROOT = Path("artifacts/week06")


def diagnostic(model, case, chunks):
    trace = extract(model, case["question"], chunks, 256)
    if trace["error"]:
        raise RuntimeError(trace["error"])
    return dict(trace=trace, verdict=recover(trace, chunks, 6))


def contexts(root, pages, gold, radius):
    chunks = []
    for i, label in enumerate(gold):
        page = pages[label["source"], label["page"]]
        assert page.sha256 == digest(Path(root)/page.source)
        pattern = r"\s+".join(re.escape(w) for w in label["phrase"].split())
        match = re.search(pattern, page.text, re.I)
        if match:
            start = max(0, match.start()-radius)
            chunks.append(SimpleNamespace(id=f"{page.source}:{page.page}:{i}", start=start,
                          source=page.source, page=page.page, method=page.method, sha256=page.sha256,
                          text=page.text[start:match.end()+radius]))
    return chunks


def main():
    model = Answerability()
    results = []
    for name, root, _, cases in references():
        if name not in ("historical", "paraphrase", "original", "exposed"):
            continue
        pages = {(p.source,p.page):p for p in load_corpus(Path(root), True, "eng", 200)[0]}
        baseline = read(ROOT/f"baseline/{name}.json")
        lookup = {r["id"]:r for r in baseline["rows"]}
        for case in cases:
            if not case["answerable"]:
                continue
            if name in ("original", "exposed") and case["id"] not in ("w4-greenhouse-02","c10"):
                continue
            gold = case["required_evidence"]
            row = lookup[case["id"]]
            exact = contexts(root, pages, gold, 0)
            restored = contexts(root, pages, gold, 500)
            results.append(dict(id=case["id"], question=case["question"],
                                sources=[vars(c) for c in exact], all_found=len(exact)==len(gold),
                                retrieval=row["retrieval"], original=row["full"], oracle=row["oracle"],
                                restored=diagnostic(model, case, restored),
                                labelled=diagnostic(model, case, exact)))
    save(ROOT/"audit.json", results)


if __name__ == "__main__":
    main()
