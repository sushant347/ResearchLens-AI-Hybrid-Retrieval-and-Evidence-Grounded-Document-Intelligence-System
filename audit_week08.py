"""Offline comparisons. This module never participates in inference."""

import argparse
import csv
import json
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import median
from zipfile import ZipFile

from numpy import percentile

from evaluate_consensus import suites
from rag.v5.baseline import read, save
from rag.v6.links import slots
from rag.v8.metrics import typed


def archives():
    for name, manifest in [
        ("week07_runs", "sha256.json"),
        ("week07_consensus_runs", "manifest.json"),
    ]:
        with ZipFile("docs/" + name + ".zip") as z:
            hashes = json.loads(z.read(manifest))
            for file, expected in hashes.items():
                if sha256(z.read(file)).hexdigest() != expected:
                    raise ValueError(file)
            print(name, len(hashes))


def currency_audit(case, prediction):
    """Slotwise diagnostic only. Do not alter any frozen score."""
    labels = case["expected_answer"]
    values = prediction["answer"].split(" | ")
    if not isinstance(labels, list):
        labels = [labels]
    if not prediction["coverage"] or len(labels) != len(values):
        return False
    return all(
        typed({"expected_answer": label}, {**prediction, "answer": value})
        and any(value in e["text"] for e in prediction["evidence"])
        for label, value in zip(labels, values, strict=True)
    )


def routing(row):
    if "second" in row["trace"]:
        return "routed"
    if row["base"]["reason"] != "no_bound_span":
        return row["base"]["reason"]
    if slots(row["question"])[1]:
        return "comparison"
    m = re.search(
        r"\b(table|figure|two|both|respectively|versus)\b",
        row["question"],
        re.IGNORECASE,
    )
    return m[0].lower() if m else "other exclusion"


def candidate_count(trace, name):
    if name not in trace:
        return "-"
    return sum(len(x) for x in trace[name]["candidates"])


def stats(rows, profile):
    yes = [r for r in rows if r["answerable"]]
    no = [r for r in rows if not r["answerable"]]
    ms = [r[profile]["wall_ms"] for r in rows]
    return {
        "n": len(yes),
        "unsupported": len(no),
        "retrieved": sum(r["retrieved"] for r in yes),
        "stable": sum(r["E0"] and r["retrieved"] for r in yes),
        "related_unsupported": sum(r["E0"] for r in no),
        "coverage": sum(r[profile]["coverage"] for r in yes),
        "accepted": sum(r[profile]["accepted"] for r in yes),
        "unsafe": sum(r[profile]["accepted"] for r in no),
        "oracle": sum(r["E7"]["coverage"] for r in yes),
        "literal": sum(r[profile]["literal"] is True for r in yes),
        "labelled": sum(r[profile]["literal"] is not None for r in yes),
        "recall": [sum(r["recall"][i] for r in yes if r["recall"]) for i in range(3)],
        "reasons": Counter(r[profile]["reason"] for r in yes),
        "p50": median(ms),
        "p95": float(percentile(ms, 95)),
    }


def audit(root, out):
    archives()
    selected = read("configs/week08_frozen.json")["selected"]
    out.mkdir(parents=True, exist_ok=False)
    inventory = []
    report = {}
    allrows = []
    for name, _, _, cases in suites(False):
        file = name + ".json"
        baseline = root / "lf-replay" / file
        old = read(baseline if baseline.exists() else root / "baseline" / file)
        new = read(root / "regression" / file)
        with ZipFile("docs/week07_consensus_runs.zip") as z:
            ref = json.loads(z.read("consensus-regression/" + file))
        if old["corpus"] != new["corpus"] or old["labels"] != new["labels"]:
            raise ValueError(name)
        rows = new["rows"]
        allrows.extend(rows)
        report[name] = stats(rows, selected)
        for c, b, a, r in zip(cases, old["rows"], ref["rows"], rows, strict=True):
            if not c["id"] == b["id"] == a["id"] == r["id"] or any(
                b[k] != a[k] for k in ("base", "3", "oracle")
            ):
                raise ValueError((name, c["id"]))
            pred = b["3"]
            cause = ""
            if not c["answerable"] and pred["accepted"]:
                cause = {
                    "exposed": "unrelated subject",
                    "paraphrase": "schedule for volume",
                    "week05_confirmatory": "conflicting logs"
                    if pred["answer"].isdigit()
                    else "color for height",
                }[name]
            elif name == "historical" and c["answerable"] and not pred["coverage"]:
                cause = (
                    "missing required citation" if pred["accepted"] else pred["reason"]
                )
            elif (
                name == "week05_confirmatory" and pred["coverage"] and not pred["exact"]
            ):
                cause = (
                    "currency format"
                    if currency_audit(c, pred)
                    else "unresolved mismatch"
                )
            trace = b["trace"]
            inventory.append(
                {
                    "suite": name,
                    "id": c["id"],
                    "audit": cause,
                    "answerable": c["answerable"],
                    "retrieved": r["retrieved"],
                    "oracle_complete": r["oracle_complete"],
                    "route": routing(b),
                    "primary": candidate_count(trace, "primary"),
                    "second": candidate_count(trace, "second"),
                    "oracle_primary": candidate_count(b["oracle_trace"], "primary"),
                    "oracle_second": candidate_count(b["oracle_trace"], "second"),
                    "control": b["base"]["reason"],
                    "reader": pred["reason"],
                    "cited": pred["coverage"],
                    "oracle_cited": b["oracle"]["coverage"],
                    "typed_currency": currency_audit(c, pred)
                    if cause == "currency format"
                    else "",
                    "candidate": r[selected]["reason"],
                    "parsed": all(r["slots"]),
                    "candidate_cited": r[selected]["coverage"],
                    "candidate_oracle": r.get("E7", {}).get("reason"),
                    "decision_changed": b["base"]["accepted"]
                    != r[selected]["accepted"],
                }
            )
    report["all"] = stats(allrows, selected)
    save(out / "counts.json", report)
    with (out / "decisions.csv").open("x", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=inventory[0])
        writer.writeheader()
        writer.writerows(inventory)
    print(Counter(r["audit"] for r in inventory))
    print(report["all"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    audit(args.root, args.output)
