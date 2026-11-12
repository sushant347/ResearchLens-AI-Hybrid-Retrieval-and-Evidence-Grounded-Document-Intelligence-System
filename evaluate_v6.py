"""Compare development controls and run a frozen structural candidate."""

import argparse
import subprocess
from hashlib import sha256
from pathlib import Path
from time import perf_counter

import numpy as np

from rag.recovery import recover
from rag.v2.documents import load_corpus
from rag.v5.answerability import MODEL, REVISION, Answerability
from rag.v5.baseline import covers, digest, read, references, retrieve, save
from rag.v5.metrics import wilson
from rag.v5.verifier import decide, extract
from rag.v6.pipeline import expand, ids_in, predict
from rag.v6.structure import StructuralIndex

DEV = Path("data/eval/week06_dev.json")
CONFIG = Path("configs/week06_frozen.json")


def hashes():
    paths = [
        Path("evaluate_v6.py"),
        Path("app_v6.py"),
        *Path("rag/v6").glob("*.py"),
        Path("rag/recovery.py"),
        Path("docs/WEEK06_PROTOCOL.md"),
        *Path("tests").glob("test_v6*.py"),
        *Path("rag/v5").glob("*.py"),
        Path("data/eval/week06_dev_manifest.json"),
    ]
    return {
        p.as_posix(): sha256(p.read_text(encoding="utf8").encode()).hexdigest()
        for p in paths
    }


def frozen():
    cfg = read(CONFIG)
    if (
        cfg["code"] != hashes()
        or cfg["revision"] != REVISION
        or cfg["margin"] != min(cfg["eligible"])[2]
    ):
        raise ValueError("Frozen inputs changed")
    return cfg


def grade(case, output):
    spans = output.get("evidence", output.get("spans", []))
    texts = [
        {
            "source": s["source"],
            "page": s["page"],
            "text": s.get("text") or (s.get("header", "") + " " + s["original"]),
        }
        for s in spans
    ]
    accepted = output["accepted"]
    covered = accepted and covers(texts, case["required_evidence"])
    exact = None
    if case.get("expected_answer") and "evidence" in output:
        exact = (
            accepted
            and output["answer"].casefold() == str(case["expected_answer"]).casefold()
        )
    return dict(
        output, coverage=covered, exact=exact, grounded=covered and exact is not False
    )


def evaluate(model, root, cases, margins, controls):
    started = perf_counter()
    pages, files, issues = load_corpus(Path(root), True, "eng", 200)
    if issues:
        raise ValueError(f"Corpus extraction errors: {issues}")
    index = StructuralIndex(pages, root)
    lookup = {(p.source, p.page): p for p in pages}
    output = {m: [] for m in margins}
    init = None
    for case, base, hits, oracle in retrieve(root, cases):
        if init is None:
            init = perf_counter() - started
        q = case["question"]
        start = perf_counter()
        ranked = index.search(q)
        expanded = expand(hits, lookup)
        candidates = ids_in(expanded, index.cells)
        enriched = {r.id for r, _ in ranked[:3]}
        stage = perf_counter()
        trace = extract(model, q, expanded, 256)
        after = perf_counter()
        direct = expand(oracle, lookup, limit=len(oracle))
        gold_trace = (
            extract(model, q, direct, 256) if oracle and direct != expanded else trace
        )
        flat = extract(model, q, hits, 256) if controls and hits != expanded else trace
        for m in margins:
            verify_start = perf_counter()
            answer = predict(q, index, expanded, trace, m, candidates)
            verification = (perf_counter() - verify_start) * 1000
            wall = base["retrieval_ms"] + (after - start) * 1000 + verification
            row = dict(
                base,
                structural=[(r.id, s) for r, s in ranked],
                cells=sorted(candidates),
                expanded=[(c.id, c.start, c.end) for c in expanded],
                trace=trace,
                oracle_trace=gold_trace,
                expansion_ms=(stage - start) * 1000,
                verify_ms=verification,
                stage_sum_ms=wall,
            )
            row["E5"] = grade(case, answer)
            row["E6"] = grade(
                case,
                predict(
                    q,
                    index,
                    direct if oracle else expanded,
                    gold_trace,
                    m,
                    ids_in(direct, index.cells) if oracle else candidates,
                ),
            )
            if controls:
                row["flat_trace"] = flat
                row["E0"] = {
                    "accepted": base["stable"],
                    "grounded": base["stable"]
                    and bool(base["retrieval"].get("complete")),
                }
                row["E1"] = grade(case, decide(flat, hits, 6))
                row["E2"] = grade(case, recover(flat, hits, 6))
                row["E3"] = grade(case, recover(trace, expanded, m))
                row["E4"] = grade(
                    case, predict(q, index, expanded, trace, m, candidates, False)
                )
                row["E7"] = grade(case, predict(q, index, expanded, trace, m, enriched))
            output[m].append(row)
    return output, {
        "files": files,
        "issues": issues,
        "init_seconds": init,
        "elapsed_seconds": perf_counter() - started,
        "records": len(index.records),
    }


def counts(rows, key):
    yes = [r[key] for r in rows if r["answerable"]]
    no = [r[key] for r in rows if not r["answerable"]]
    return {
        "grounded": wilson(sum(v["grounded"] for v in yes), len(yes)),
        "unsupported": wilson(sum(v["accepted"] for v in no), len(no)),
        "rejected": sum(not v["accepted"] for v in yes),
        "insufficient": sum(v["accepted"] and not v["grounded"] for v in yes),
        "exact": sum(v.get("exact") is True for v in yes),
    }


def report(path, rows, meta):
    results = {k: counts(rows, k) for k in rows[0] if k.startswith("E")}
    groups = {}
    for label in ("category", "family"):
        groups[label] = {
            str(name): counts([r for r in rows if r[label] == name], "E5")
            for name in {r[label] for r in rows}
        }
    latency = {
        k: np.percentile([r[k] for r in rows], [50, 95]).tolist()
        for k in ("retrieval_ms", "expansion_ms", "verify_ms", "stage_sum_ms")
    }
    save(
        path,
        {
            "metadata": meta,
            "summary": results,
            "groups": groups,
            "latency": latency,
            "rows": rows,
        },
    )
    print(
        path,
        [
            (
                k,
                v["grounded"]["count"],
                v["unsupported"]["count"] if v["unsupported"] else 0,
                v["insufficient"],
            )
            for k, v in results.items()
        ],
        flush=True,
    )
    return results["E5"], latency["stage_sum_ms"][0]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["dev", "regression", "external"])
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--manifest", type=Path)
    args = p.parse_args()
    dev = args.action == "dev"
    margins = [3, 6] if dev else [frozen()["margin"]]
    if dev:
        if any(
            digest(k) != v
            for k, v in read("data/eval/week06_dev_manifest.json").items()
        ):
            p.error("Development inputs changed")
        suites = [("dev", "data/week06_dev", DEV, read(DEV))]
    elif args.action == "regression":
        suites = list(references()) + [
            (
                "week05",
                "data/week05_confirmatory",
                "data/eval/week05_confirmatory.json",
                read("data/eval/week05_confirmatory.json"),
            )
        ]
    else:
        if not args.manifest:
            p.error("Custodian manifest required")
        manifest = read(args.manifest)
        if not manifest.get("independently_reviewed") or not manifest.get("custodian"):
            p.error("Independent custody required")
        labels = Path(manifest["labels"])
        root = Path(manifest["root"])
        observed = {
            f.relative_to(root).as_posix() for f in root.rglob("*") if f.is_file()
        }
        if (
            observed != set(manifest["files"])
            or digest(labels) != manifest["labels_sha256"]
            or any(digest(root / k) != v for k, v in manifest["files"].items())
        ):
            p.error("External hashes changed")
        cases = read(labels)
        if (
            not cases
            or len({c["id"] for c in cases}) != len(cases)
            or any(
                c["split"] != "test"
                or bool(c["required_evidence"]) != c["answerable"]
                or c["answerable"]
                and not isinstance(c.get("expected_answer"), str)
                for c in cases
            )
        ):
            p.error("Invalid external labels")
        suites = [("external", root, labels, cases)]
    args.output.mkdir(parents=True, exist_ok=False)
    model = Answerability()
    meta = {
        "model": MODEL,
        "revision": REVISION,
        "code": hashes(),
        "threads": model.torch.get_num_threads(),
        "load_seconds": model.load_seconds,
        "commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
    }
    scores = {m: [] for m in margins}
    for name, root, labels, cases in suites:
        for repeat in range(2 if dev else 1):
            outputs, run = evaluate(model, root, cases, margins, dev)
            for m, rows in outputs.items():
                path = args.output / f"{name}-{m}-{repeat}.json"
                scores[m].append(
                    report(
                        path, rows, dict(meta, **run, margin=m, labels=digest(labels))
                    )
                )
    if dev:
        eligible = []
        for m, runs in scores.items():
            if all(
                s["unsupported"]["rate"] <= 0.05 and not s["insufficient"]
                for s, _ in runs
            ):
                eligible.append(
                    (
                        -sum(s["grounded"]["count"] for s, _ in runs),
                        np.mean([lat for _, lat in runs]),
                        m,
                    )
                )
        if not eligible:
            raise SystemExit("No eligible candidate")
        save(
            args.output / "selection.json",
            dict(
                meta,
                margin=min(eligible)[2],
                eligible=eligible,
                top_k=3,
                depth=10,
                context_chars=240,
                budget=256,
            ),
        )


if __name__ == "__main__":
    main()
