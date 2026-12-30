"""Evaluate an opt-in second reader without changing the frozen Week 7 runner."""

import argparse
import json
import subprocess
from hashlib import sha256
from pathlib import Path
from time import perf_counter

from evaluate_v6 import counts
from evaluate_v7 import score, selected, window
from rag.consensus import MODEL, REVISION, SecondReader, consensus, eligible
from rag.embeddings import Embedder
from rag.v2.documents import load_corpus
from rag.v3.pipeline import prepare
from rag.v3.sparse import BM25
from rag.v5.answerability import Answerability
from rag.v5.baseline import digest, found, read, references, save
from rag.v5.verifier import extract
from rag.v7.bundle import answer
from rag.v7.hierarchy import ContextIndex

CONFIG = Path("configs/week07_consensus.json")


def hashes():
    paths = [
        Path(__file__),
        Path("rag/consensus.py"),
        Path("docs/WEEK07_READER_PROTOCOL.md"),
    ]
    return {
        p.name: sha256(p.read_text(encoding="utf8").encode()).hexdigest() for p in paths
    }


class Readers:
    def __init__(self):
        self.config = selected()
        self.first = Answerability()
        self.second = SecondReader()
        self.embedder = Embedder()


class Corpus:
    def __init__(self, root, readers):
        root = Path(root)
        self.readers = readers
        pages, self.files, issues = corpus = load_corpus(root, True, "eng", 200)
        if issues:
            raise ValueError(issues)
        self.pages = {(p.source, p.page): p for p in pages}
        self.index = ContextIndex(pages, root)
        self.vector = prepare(root, corpus, readers.embedder).index
        self.sparse = BM25(self.vector.chunks)

    def run(self, q, margins, oracle=None, filters=None):
        start = perf_counter()
        filters = filters or {}
        hits = (
            oracle
            if oracle is not None
            else [c for c, _ in self.sparse.search(q, 3, **filters)]
        )
        chunks = window(hits, self.pages, self.readers.config["radius"])
        primary = extract(self.readers.first, q, chunks, 256)
        base = answer(q, self.index, chunks, primary, self.readers.config["margin"])
        trace = dict(primary=primary, base=base, ranked=[c.id for c in hits])
        predictions = {str(m): base for m in margins}
        if eligible(q, base):
            added = []
            if oracle is None:
                added = [
                    h.chunk
                    for h in self.vector.search(q, 2, **filters)
                    if h.chunk not in hits
                ]
            pool = chunks + window(added, self.pages, self.readers.config["radius"])
            witness = extract(self.readers.first, q, pool, 384)
            second = extract(self.readers.second, q, pool, 384)
            if witness["error"] or second["error"]:
                raise RuntimeError(witness["error"] or second["error"])
            trace.update(added=[c.id for c in added], witness=witness, second=second)
            for m in margins:
                predictions[str(m)] = consensus(q, pool, witness, second, m)
        return dict(
            trace=trace, predictions=predictions, ms=(perf_counter() - start) * 1000
        )


def suites(dev):
    for name, root, path, cases in references():
        if dev:
            if name not in ("original", "historical"):
                continue
            cases = [c for c in read(path) if c["split"] == "dev"]
        elif name == "original":
            cases = [c for c in cases if c["split"] == "test"]
        yield name, root, path, cases
    if not dev:
        for name in ["week05_confirmatory", "week06_dev", "week07_dev"]:
            path = Path("data/eval") / (name + ".json")
            yield name, Path("data") / name, path, read(path)


def evaluate(corpus, cases, margins, dev):
    rows = []
    for case in cases:
        q = case["question"]
        run = corpus.run(q, margins, filters=case.get("filters"))
        record = dict(
            id=case["id"],
            question=q,
            answerable=case["answerable"],
            base=score(case, run["trace"]["base"]),
            timing_ms=run["ms"],
            trace=run["trace"],
        )
        for k, v in run["predictions"].items():
            record[k] = score(case, v)
        if not dev:
            direct = [
                c
                for c in corpus.vector.chunks
                if any(found(c, g) for g in case["required_evidence"])
            ]
            oracle = corpus.run(q, margins, oracle=direct) if direct else run
            record["oracle_trace"] = oracle["trace"]
            record["oracle"] = score(case, oracle["predictions"][str(margins[0])])
        rows.append(record)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["dev", "regression", "ask"])
    parser.add_argument("--output", type=Path)
    parser.add_argument("--data", type=Path)
    parser.add_argument("--question")
    args = parser.parse_args()
    dev = args.mode == "dev"
    if dev:
        margins = [0, 3, 6]
    else:
        config = read(CONFIG)
        if config["files"] != hashes() or config["revision"] != REVISION:
            parser.error("Reader freeze differs from source")
        margins = [config["margin"]]
    if args.mode != "ask":
        if not args.output:
            parser.error("Require a fresh output directory")
        args.output.mkdir(parents=True, exist_ok=False)
    elif not args.data or not args.question:
        parser.error("Require --data and --question")
    readers = Readers()
    if args.mode == "ask":
        run = Corpus(args.data, readers).run(args.question, margins)
        response = run["predictions"][str(margins[0])]
        print(
            json.dumps(response, indent=2)
            if response["accepted"]
            else "Insufficient evidence. " + response["reason"]
        )
        return
    meta = dict(
        model=MODEL,
        revision=REVISION,
        files=hashes(),
        threads=readers.first.torch.get_num_threads(),
        second_load_seconds=readers.second.load_seconds,
        commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
    )
    all_rows = []
    for name, root, path, cases in suites(dev):
        corpus = Corpus(root, readers)
        rows = evaluate(corpus, cases, margins, dev)
        keys = ["base", *map(str, margins)] + ([] if dev else ["oracle"])
        results = {k: counts(rows, k) for k in keys}
        save(
            args.output / (name + ".json"),
            dict(
                metadata=meta,
                corpus=corpus.files,
                labels=digest(path),
                summary=results,
                rows=rows,
            ),
        )
        print(
            name,
            [
                (
                    k,
                    v["grounded"]["count"],
                    v["unsupported"]["count"],
                    v["insufficient"],
                )
                for k, v in results.items()
            ],
            flush=True,
        )
        all_rows.extend(rows)
    if dev:
        eligible_settings = []
        for m in margins:
            summary = counts(all_rows, str(m))
            if summary["unsupported"]["rate"] <= 0.05 and not summary["insufficient"]:
                eligible_settings.append((summary["grounded"]["count"], m))
        if not eligible_settings:
            raise SystemExit("No eligible setting")
        save(
            args.output / "selection.json",
            dict(meta, margin=max(eligible_settings)[1], eligible=eligible_settings),
        )


if __name__ == "__main__":
    main()
