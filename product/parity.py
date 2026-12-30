"""Offline release check only. Never imported by the local server."""

import argparse
import json
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace

import numpy as np

from evaluate_consensus import suites
from evaluate_v4 import score
from rag.embeddings import Embedder
from rag.v2.documents import load_corpus
from rag.v3.gate import EvidenceGate
from rag.v3.pipeline import prepare
from rag.v3.sparse import BM25
from rag.v4.pipeline import Pipeline
from rag.v5.baseline import save

from .search import PROFILE, Query, Search


def write_report(results, output=None):
    if output is None:
        save(Path("artifacts/week09/parity.json"), results)
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf8") as stream:
        json.dump(results, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def main(output=None):
    if output is not None and output.exists():
        raise FileExistsError(output)
    started = perf_counter()
    model = Embedder()
    results = {"load_seconds": perf_counter() - started, "suites": {}}
    totals = [0] * 4
    for name, root, _, cases in suites(False):
        corpus = load_corpus(root, True, "eng", 200)
        index = prepare(root, corpus, model).index
        service = Search(index)
        cli = Pipeline(PROFILE, BM25(index.chunks), None, None)
        gate = EvidenceGate(index)
        times = []
        counts = [0] * 4
        for c in cases:
            q = c["question"]
            filters = c.get("filters", {})
            hits, _, _ = cli.run(q, gate=False, **filters)
            cosine = gate.score(q, [SimpleNamespace(chunk=h) for h in hits])
            start = perf_counter()
            rows, s, passed = service.ranked(Query(query=q, **filters))
            times.append((perf_counter() - start) * 1000)
            if (
                hits != [x for x, _ in rows]
                or s != cosine
                or passed != (cosine is not None and cosine >= 0.375)
            ):
                raise ValueError((name, c["id"]))
            ok = c["answerable"] and score(hits, c["required_evidence"])["complete"]
            counts = [
                a + int(b)
                for a, b in zip(
                    counts,
                    [1, ok, ok and passed, passed and not c["answerable"]],
                    strict=True,
                )
            ]
        totals = [x + y for x, y in zip(totals, counts, strict=True)]
        results["suites"][name] = {
            "counts": counts,
            "ms": np.percentile(times, [50, 95]).tolist(),
        }
        print(name, counts, flush=True)
    results["totals"] = totals
    write_report(results, output)
    print(results)
    if totals != [353, 184, 166, 138]:
        raise ValueError(totals)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        help="New report path. Refuses to overwrite an existing report.",
    )
    main(parser.parse_args().output)
