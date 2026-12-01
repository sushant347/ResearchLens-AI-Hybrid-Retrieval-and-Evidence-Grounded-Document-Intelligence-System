"""Controlled BM25 replay and gold-chunk oracle."""
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace

from evaluate_v4 import found, score
from rag.embeddings import Embedder
from rag.v2.documents import load_corpus
from rag.v3.gate import EvidenceGate
from rag.v3.pipeline import prepare
from rag.v3.sparse import BM25
from rag.v4.evidence import verify


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf8"))


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf8")


def covers(spans, labels):
    return bool(labels) and all(any(found(SimpleNamespace(**span), g) for span in spans)
                                for g in labels)


def retrieve(data, cases):
    data = Path(data)
    index = prepare(data, load_corpus(data, True, "eng", 200), Embedder()).index
    gate = EvidenceGate(index)
    search = BM25(index.chunks)
    for case in cases:
        q = case["question"]
        gold = case["required_evidence"]
        start = perf_counter()
        ranked = search.search(q, 10, **case.get("filters", {}))
        hits = [c for c, _ in ranked[:3]]
        elapsed = (perf_counter() - start) * 1000
        cosine = gate.score(q, [SimpleNamespace(chunk=c) for c in hits])
        oracle = [c for c in index.chunks if any(found(c, g) for g in gold)]
        row = dict(id=case["id"], question=q, category=case.get("category","historical"),
                   family=case.get("family"), split=case["split"], answerable=bool(gold),
                   ranking=[(c.id, s) for c, s in ranked], retrieval_ms=elapsed,
                   cosine=cosine, stable=cosine is not None and cosine >= .375,
                   retrieval=score(hits, gold) if gold else {},
                   oracle_complete=bool(gold) and score(oracle, gold)["complete"])
        yield case, row, hits, oracle


def rules(question, chunks, gold):
    start = perf_counter()
    verdict = verify(question, [(c.id, c.text) for c in chunks], 1.)
    lookup = {c.id: c for c in chunks}
    spans = [dict(source=lookup[i].source, page=lookup[i].page, text=text, chunk=i)
             for i, text in zip(verdict.span_ids, verdict.spans)]
    return dict(accepted=verdict.supported, reason=verdict.reason, spans=spans,
                grounded=covers(spans, gold), ms=1000*(perf_counter()-start))


def references():
    for name, root, labels in [
        ("original", "data/week04", "data/eval/week04.json"),
        ("paraphrase", "data/week04", "data/eval/week04_paraphrase.json"),
        ("exposed", "data/week04_confirmatory", "data/eval/week04_confirmatory.json"),
        ("historical", "artifacts/week02/corpus", "artifacts/week04/frozen.json"),
    ]:
        cases = [c for c in read(labels) if name != "historical" or c["split"] == "test"]
        yield name, root, labels, cases


if __name__ == "__main__":
    for name, root, labels, cases in references():
        rows = []
        for case, row, hits, oracle in retrieve(root, cases):
            for key, chunks in [("rules", hits), ("oracle", oracle)]:
                row[key] = rules(case["question"], chunks, case["required_evidence"])
            row["failure"] = ("unsupported_accept" if row["rules"]["accepted"] else "correct_reject"
                              ) if not row["answerable"] else (
                "extraction_or_segmentation" if not row["oracle_complete"] else
                "retrieval" if not row["retrieval"]["complete"] else
                "covered" if row["rules"]["grounded"] else row["rules"]["reason"])
            rows.append(row)
        save(f"artifacts/week05/baseline/{name}.json", dict(dataset=digest(labels), rows=rows,
             corpus={p.name:digest(p) for p in Path(root).iterdir() if p.is_file()}))
        print(name, len(rows), sum(r["rules"]["grounded"] for r in rows))
