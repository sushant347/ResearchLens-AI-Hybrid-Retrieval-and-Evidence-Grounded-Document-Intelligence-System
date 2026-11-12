"""Rescore archived cited answers with the legacy ordered-list answer schema."""

import argparse
from pathlib import Path

from evaluate_v6 import counts, grade
from rag.v5.baseline import digest, read, save


def rescore(run, labels):
    if run["metadata"]["labels"] != digest(labels):
        raise ValueError("Wrong label file")
    lookup = {case["id"]: case for case in read(labels)}
    rows = []
    for row in run["rows"]:
        case = lookup[row["id"]].copy()
        if case["question"] != row["question"]:
            raise ValueError("Question changed")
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
    return dict(summary={key: counts(rows, key) for key in ("E5", "E6")}, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("predictions", type=Path)
    parser.add_argument("labels", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Use a new output file")
    result = rescore(read(args.predictions), args.labels)
    save(args.output, dict(result, predictions=digest(args.predictions)))
    print(result["summary"])
