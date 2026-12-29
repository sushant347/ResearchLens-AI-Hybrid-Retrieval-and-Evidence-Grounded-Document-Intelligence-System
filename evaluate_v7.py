"""Run Week 7 evaluations in a new directory."""

import argparse
import subprocess
from copy import copy
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from time import perf_counter

from evaluate_v6 import frozen, grade, report
from rag.recovery import recover
from rag.v2.documents import load_corpus
from rag.v5.answerability import Answerability
from rag.v5.baseline import digest, read, references, retrieve, save
from rag.v5.verifier import extract
from rag.v6.pipeline import ids_in, predict
from rag.v7.bundle import answer
from rag.v7.hierarchy import ContextIndex

DEV = Path("data/eval/week07_dev.json")
CONFIG = Path("configs/week07_frozen.json")


def fingerprints():
    files = [
        Path("evaluate_v7.py"),
        Path("app_v7.py"),
        Path("docs/WEEK07_PROTOCOL.md"),
        Path("data/eval/week07_dev_manifest.json"),
        *Path("rag/v7").glob("*.py"),
        *Path("tests").glob("test_v7*.py"),
    ]
    return {
        p.as_posix(): sha256(p.read_text(encoding="utf8").encode()).hexdigest()
        for p in files
    }


def selected():
    config = read(CONFIG)
    if config["source"] != fingerprints() or config["base"] != frozen():
        raise ValueError("Frozen source mismatch")
    if [config["radius"], config["margin"]] != min(config["eligible"])[-2:]:
        raise ValueError("Changed selection")
    return config


def score(case, result):
    label = case.get("expected_answer")
    if isinstance(label, list):
        case = dict(case, expected_answer=" | ".join(label))
    evidence = []
    for item in result.get("evidence", []):
        text = (
            item.get("text")
            or (
                item["header"].replace(" | ", " ")
                if item["status"] == "pdf_grid"
                else item["header"]
            )
            + " "
            + item["original"]
        )
        if "parent" in item:
            text = item["parent"]["original"] + " " + text
        evidence.append(dict(item, text=text))
    return (
        grade(case, dict(result, evidence=evidence))
        if "evidence" in result
        else grade(case, result)
    )


def window(chunks, pages, radius):
    expanded = []
    for chunk in chunks:
        page = pages[chunk.source, chunk.page]
        start = max(0, chunk.start - radius)
        end = min(len(page.text), chunk.end + radius)
        expanded.append(replace(chunk, start=start, end=end, text=page.text[start:end]))
    return expanded


def evaluate(model, root, cases, settings, controls):
    start = perf_counter()
    pages, files, issues = load_corpus(Path(root), True, "eng", 200)
    if issues:
        raise ValueError(issues)
    index = ContextIndex(pages, root)
    flat = copy(index)
    flat.cells = index.flat_cells
    lookup = {(p.source, p.page): p for p in pages}
    indexed = perf_counter()
    groups = {s: [] for s in settings}
    for case, row, hits, oracle in retrieve(root, cases):
        q = case["question"]
        before = perf_counter()
        ranked = index.search(q)
        ranking_ms = (perf_counter() - before) * 1000
        if controls:
            raw = extract(model, q, hits, 256)
            row["E0"] = {
                "accepted": row["stable"],
                "grounded": row["stable"] and bool(row["retrieval"].get("complete")),
            }
            row["E1"] = score(case, recover(raw, hits, 6))
            old = window(hits, lookup, 240)
            previous = extract(model, q, old, 256) if old != hits else raw
            row["E2"] = score(
                case, predict(q, flat, old, previous, 6, ids_in(old, flat.cells))
            )
        for radius in sorted({r for r, m in settings}):
            tick = perf_counter()
            chunks = window(hits, lookup, radius)
            expanded = perf_counter()
            trace = extract(model, q, chunks, 256)
            end = perf_counter()
            direct = window(oracle, lookup, radius) if oracle else chunks
            gold = extract(model, q, direct, 256) if direct != chunks else trace
            for size, margin in settings:
                if size != radius:
                    continue
                tick2 = perf_counter()
                result = answer(q, index, chunks, trace, margin)
                elapsed = (perf_counter() - tick2) * 1000
                record = dict(
                    row,
                    trace=trace,
                    oracle_trace=gold,
                    structural=[(r.id, s) for r, s in ranked],
                    expanded=[(c.id, c.start, c.end) for c in chunks],
                    verify_ms=elapsed,
                    expansion_ms=ranking_ms + (expanded - tick) * 1000,
                    stage_sum_ms=row["retrieval_ms"]
                    + ranking_ms
                    + (end - tick) * 1000
                    + elapsed,
                )
                record["E5"] = score(case, result)
                record["E6"] = score(case, answer(q, index, direct, gold, margin))
                if controls:
                    for level in (3, 4):
                        record[f"E{level}"] = score(
                            case, answer(q, index, chunks, trace, margin, level)
                        )
                groups[size, margin].append(record)
    return groups, {
        "files": files,
        "seconds": perf_counter() - start,
        "structure_seconds": indexed - start,
        "uncertain": index.uncertain,
    }


def external(path):
    manifest = read(path)
    if (
        not manifest.get("custodian")
        or manifest.get("independently_reviewed") is not True
    ):
        raise ValueError("Independent custody required")
    if manifest["candidate_sha256"] != digest(CONFIG):
        raise ValueError("Candidate mismatch")
    root, labels = Path(manifest["root"]), Path(manifest["labels"])
    actual = {
        p.relative_to(root).as_posix(): digest(p)
        for p in root.rglob("*")
        if p.is_file()
    }
    if actual != manifest["files"] or digest(labels) != manifest["labels_sha256"]:
        raise ValueError("Protected input changed")
    cases = read(labels)
    if not cases or len({c["id"] for c in cases}) != len(cases):
        raise ValueError("Missing or duplicate cases")
    for c in cases:
        if (
            c["split"] != "test"
            or not c["family"]
            or not c["category"]
            or c["answerable"] != bool(c["required_evidence"])
            or c["answerable"]
            and not isinstance(c["expected_answer"], str)
        ):
            raise ValueError("Invalid case")
    return [("external", root, labels, cases)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["dev", "regression", "external"])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    dev = args.action == "dev"
    if dev:
        if any(
            digest(f) != h
            for f, h in read("data/eval/week07_dev_manifest.json").items()
        ):
            parser.error("Development files changed")
        suites = [("dev", "data/week07_dev", DEV, read(DEV))]
        settings = [(s, m) for s in (120, 240) for m in (3, 6)]
    else:
        config = selected()
        settings = [(config["radius"], config["margin"])]
        if args.action == "external":
            if not args.manifest:
                parser.error("Private manifest required")
            suites = external(args.manifest)
        else:
            suites = list(references())
            for name in ("week05_confirmatory", "week06_dev"):
                path = Path("data/eval") / (name + ".json")
                suites.append((name, Path("data") / name, path, read(path)))
    args.output.mkdir(parents=True, exist_ok=False)
    model = Answerability()
    meta = {
        "source": fingerprints(),
        "base": frozen(),
        "threads": model.torch.get_num_threads(),
        "load_seconds": model.load_seconds,
        "commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
    }
    scores = {s: [] for s in settings}
    for name, root, labels, cases in suites:
        for repeat in range(2 if dev else 1):
            groups, details = evaluate(
                model, root, cases, settings, args.action != "regression"
            )
            for (radius, margin), rows in groups.items():
                path = args.output / f"{name}-{radius}-{margin}-{repeat}.json"
                scores[radius, margin].append(
                    report(
                        path,
                        rows,
                        dict(
                            meta,
                            **details,
                            radius=radius,
                            margin=margin,
                            labels=digest(labels),
                        ),
                    )
                )
    if dev:
        eligible = []
        for (radius, margin), runs in scores.items():
            if all(
                r["unsupported"]["rate"] <= 0.05 and not r["insufficient"]
                for r, t in runs
            ):
                eligible.append(
                    (
                        -sum(r["grounded"]["count"] for r, t in runs),
                        sum(t for r, t in runs) / len(runs),
                        radius,
                        margin,
                    )
                )
        if not eligible:
            raise SystemExit("No eligible setting")
        _, _, radius, margin = min(eligible)
        save(
            args.output / "selection.json",
            dict(meta, eligible=eligible, radius=radius, margin=margin),
        )


if __name__ == "__main__":
    main()
