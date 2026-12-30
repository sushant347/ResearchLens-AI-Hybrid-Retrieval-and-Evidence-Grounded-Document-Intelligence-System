"""Measure a resident CPU query from BM25 search through final citation serialization."""
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from evaluate_v7 import DEV, selected, window
from rag.embeddings import Embedder
from rag.v2.documents import load_corpus
from rag.v3.pipeline import prepare
from rag.v3.sparse import BM25
from rag.v5.answerability import Answerability
from rag.v5.baseline import digest, read
from rag.v5.verifier import extract
from rag.v7.bundle import answer
from rag.v7.hierarchy import ContextIndex


def main():
    config = selected()
    root = Path("data/week07_dev")
    model = Answerability()
    start = perf_counter()
    corpus = load_corpus(root, True, "eng", 200)
    pages = {(p.source, p.page): p for p in corpus[0]}
    index = ContextIndex(corpus[0], root)
    sparse = BM25(prepare(root, corpus, Embedder()).index.chunks)
    preparation = perf_counter() - start

    def run(question):
        tick = perf_counter()
        hits = [c for c, _ in sparse.search(question, 10)[:3]]
        index.search(question)
        chunks = window(hits, pages, config["radius"])
        trace = extract(model, question, chunks, 256)
        verdict = answer(question, index, chunks, trace, config["margin"])
        json.dumps(verdict)
        return (perf_counter() - tick) * 1000

    cases = read(DEV)
    first = run(cases[0]["question"])
    samples = [[run(case["question"]) for case in cases] for _ in range(2)]
    print(json.dumps({
        "labels": digest(DEV), "model_seconds": model.load_seconds,
        "index_seconds": preparation, "first_ms": first, "samples_ms": samples,
        "p50_p95_ms": np.percentile(samples, [50, 95]).tolist()
    }))


if __name__ == "__main__":
    main()
