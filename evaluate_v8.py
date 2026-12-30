"""Week 8 research runner. Use fresh output directories."""

import argparse
import json
import os
import subprocess
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace

from evaluate_consensus import Corpus, Readers, suites
from evaluate_v4 import score as retrieved
from evaluate_v6 import counts
from rag.v3.gate import EvidenceGate
from rag.v4.evidence import parts
from rag.v5.baseline import digest, found, read, save
from rag.v8.candidate_pool import discover
from rag.v8.metrics import choose, inject, measure, recall
from rag.v8.proposition import parse
from rag.v8.verifier import verify

CONFIG = Path("configs/week08_frozen.json")
DEV = Path("data/eval/week08_dev.json")
GRID = [f"E{n}-{margin}" for n in (3, 4, 5) for margin in (0, 3)]


def fingerprints():
    sources = [
        *Path("rag").rglob("*.py"),
        *Path(".").glob("evaluate*.py"),
        Path("docs/WEEK08_PROTOCOL.md"),
        Path("requirements-week04-lock.txt"),
        *Path("configs").glob("week07*.json"),
    ]
    result = {
        p.as_posix(): sha256(p.read_text(encoding="utf8").encode()).hexdigest()
        for p in sources
    }
    cache = Path(os.environ["HF_HOME"]) / "hub"
    for rev in [
        "934656cdda79824eabf503ed56e15c01ddbdbe3f",
        "adc3b06f79f797d1c575d5479d6f5efe54a9e3b4",
        "1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
    ]:
        root = next(cache.glob("*/snapshots/" + rev))
        for p in root.iterdir():
            if p.suffix in (".safetensors", ".json", ".txt"):
                result[rev + "/" + p.name] = digest(p)
        if rev + "/model.safetensors" not in result:
            raise ValueError("Missing weights")
    return result


def timed(corpus, q, hits, pool, key, retrieval):
    profile, margin = key.split("-")
    start = perf_counter()
    answer = verify(
        q, hits, corpus.pages, corpus.index.cells, pool, profile, int(margin)
    )
    cost = (perf_counter() - start) * 1000
    elapsed = (
        cost
        + retrieval
        + sum(v["wall_ms"] for k, v in pool.items() if k == "first" or profile == "E5")
    )
    return answer, {"ms": elapsed, "verification_ms": cost}


def run(corpus, cases, keys, dev):
    gate = EvidenceGate(corpus.vector)
    rows = []
    for case in cases:
        q = case["question"]
        gold = case["required_evidence"]
        start = perf_counter()
        hits = [c for c, _ in corpus.sparse.search(q, 3, **case.get("filters", {}))]
        retrieval = (perf_counter() - start) * 1000
        pool = discover(
            corpus.readers, q, hits, second=any(k.startswith("E5") for k in keys)
        )
        if not dev:
            normal, times = timed(corpus, q, hits, pool, keys[0], retrieval)
            times["wall_ms"] = (perf_counter() - start) * 1000
        cosine = gate.score(q, [SimpleNamespace(chunk=c) for c in hits])
        row = {
            "id": case["id"],
            "family": case.get("family"),
            "category": case.get("category"),
            "answerable": case["answerable"],
            "slots": [asdict(s) if (s := parse(x)) else None for x in parts(q)],
            "ranked": [c.id for c in hits],
            "retrieval_ms": retrieval,
            "E0": cosine is not None and cosine >= 0.375,
            "cosine": cosine,
            "pool": pool,
            "recall": recall(case, pool),
            "retrieved": bool(gold) and retrieved(hits, gold)["complete"],
        }
        for key in keys:
            answer, timing = (
                timed(corpus, q, hits, pool, key, retrieval) if dev else (normal, times)
            )
            row[key] = {**measure(case, answer), **timing}
        oracle = [c for c in corpus.vector.chunks if any(found(c, g) for g in gold)]
        row["oracle_complete"] = bool(gold) and retrieved(oracle, gold)["complete"]
        if dev and gold:
            answer, _ = timed(corpus, q, oracle, inject(case, oracle), "E4-0", 0)
            row["injected"] = measure(case, answer)
        if not dev and gold:
            op = discover(corpus.readers, q, oracle, second=keys[0].startswith("E5"))
            row["oracle_pool"] = op
            row["oracle_recall"] = recall(case, op)
            answer, timing = timed(corpus, q, oracle, op, keys[0], 0)
            row["E7"] = {**measure(case, answer), **timing}
        rows.append(row)
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["dev", "regression", "ask"])
    p.add_argument("--output", type=Path)
    p.add_argument("--data", type=Path)
    p.add_argument("--question")
    a = p.parse_args()
    dev = a.mode == "dev"
    files = fingerprints()
    if dev:
        for path, h in read(DEV.with_name("week08_dev_manifest.json"))["files"].items():
            if digest(path) != h:
                p.error("Development fixture drift: " + path)
        keys = GRID
    else:
        config = read(CONFIG)
        if config["files"] != files:
            p.error("Frozen sources or models changed")
        keys = [config["selected"]]
    if a.mode != "ask":
        if not a.output:
            p.error("Missing output")
        a.output.mkdir(parents=True, exist_ok=False)
    elif not a.question or not a.data:
        p.error("Supply question and data")
    start = perf_counter()
    readers = Readers()
    load = perf_counter() - start
    if a.mode == "ask":
        corpus = Corpus(a.data, readers)
        hits = [c for c, _ in corpus.sparse.search(a.question, 3)]
        pool = discover(readers, a.question, hits, keys[0].startswith("E5"))
        result, _ = timed(corpus, a.question, hits, pool, keys[0], 0)
        print(
            "Experimental cited answer"
            if result["accepted"]
            else "Insufficient evidence"
        )
        print(json.dumps(result, indent=2))
        return
    meta = {
        "commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
        "files": files,
        "reader_load_s": load,
        "threads": readers.first.torch.get_num_threads(),
    }
    for name, root, path, cases in (
        [("dev", "data/week08_dev", DEV, read(DEV))] if dev else suites(False)
    ):
        start = perf_counter()
        corpus = Corpus(root, readers)
        indexing = perf_counter() - start
        rows = run(corpus, cases, keys, dev)
        summary = {k: counts(rows, k) for k in keys}
        save(
            a.output / (name + ".json"),
            {
                "metadata": meta,
                "index_s": indexing,
                "labels": digest(path),
                "corpus": corpus.files,
                "rows": rows,
                "summary": summary,
            },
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
                for k, v in summary.items()
            ],
            flush=True,
        )
        if dev:
            save(
                a.output / "selection.json",
                dict(
                    meta,
                    selected=choose(rows, keys),
                    development=digest(a.output / "dev.json"),
                ),
            )


if __name__ == "__main__":
    main()
