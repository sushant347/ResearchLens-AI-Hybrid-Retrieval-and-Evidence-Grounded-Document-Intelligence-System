"""Rescore archived cited answers with the legacy ordered-list answer schema."""

import argparse
import json
from pathlib import Path

from evaluate_v6 import counts, grade
from rag.v5.baseline import digest, read


def write_report(output, result):
    payload = json.dumps(result, indent=2, ensure_ascii=False)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf8") as stream:
        stream.write(payload + "\n")


def breakdown(rows, key):
    supported = [r for r in rows if r["answerable"]]
    summary = counts(rows, key)
    summary["coverage"] = sum(r[key]["coverage"] for r in supported)
    summary["evidence_missing"] = [
        r["id"] for r in supported if r[key]["accepted"] and not r[key]["coverage"]
    ]
    summary["answer_mismatch"] = [
        r["id"] for r in supported if r[key]["coverage"] and r[key]["exact"] is False
    ]
    summary["exact_labels"] = sum(r[key]["exact"] is not None for r in supported)
    return summary


def rescore(run, labels):
    if run["metadata"]["labels"] != digest(labels):
        raise ValueError("Wrong label file")
    cases = read(labels)
    lookup = {case["id"]: case for case in cases}
    if len(lookup) != len(cases):
        raise ValueError("Duplicate label IDs")
    predictions = run["rows"]
    ids = {row["id"] for row in predictions}
    if not predictions or len(ids) != len(predictions) or not ids <= lookup.keys():
        raise ValueError("Missing, duplicate or unknown prediction IDs")
    splits = {lookup[key]["split"] for key in ids}
    expected = {case["id"] for case in cases if case["split"] in splits}
    if expected != ids:
        raise ValueError("Incomplete prediction split")
    rows = []
    for row in run["rows"]:
        case = lookup[row["id"]].copy()
        if any(case[field] != row[field] for field in ("question", "split", "answerable")):
            raise ValueError("Prediction metadata changed")
        if isinstance(case.get("expected_answer"), list):
            case["expected_answer"] = " | ".join(map(str, case["expected_answer"]))
        record = dict(id=row["id"], answerable=case["answerable"])
        for key in ("E5", "E6"):
            # PDF headers are serialized with artificial grid separators.
            evidence = []
            for span in row[key]["evidence"]:
                if span.get("status") == "pdf_grid":
                    span = dict(
                        span,
                        text=span["header"].replace(" | ", " ")
                        + " "
                        + span["original"],
                    )
                evidence.append(span)
            record[key] = grade(case, dict(row[key], evidence=evidence))
        rows.append(record)
    return dict(summary={key: breakdown(rows, key) for key in ("E5", "E6")}, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("predictions", type=Path)
    parser.add_argument("labels", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Use a new output file")
    result = rescore(read(args.predictions), args.labels)
    write_report(args.output, dict(result, predictions=digest(args.predictions)))
    print(result["summary"])
