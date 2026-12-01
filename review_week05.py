"""Prepare an unscored review worksheet for a human assessor."""
import argparse
import csv
from random import Random

from evaluate_recovery import OUT, selected, suites
from rag.v5.baseline import read


def worksheet():
    config = selected()
    records = []
    for name, root, cases in suites():
        run = read(OUT / f"{name}.json")
        if run["metadata"]["inputs"] != config["inputs"] or run["metadata"]["margin"] != config["margin"]:
            raise ValueError("Mismatched recovery run")
        questions = {case["id"]: case["question"] for case in cases}
        if len(questions) != len(run["rows"]):
            raise ValueError("Incomplete evaluation")
        for row in run["rows"]:
            if questions.pop(row["id"]) != row["question"]:
                raise ValueError("Mismatched benchmark")
            verdict = row["full"]
            sources = [f"[S{i}] {s['evidence_id']}" for i, s in enumerate(verdict["spans"], 1)]
            records.append(dict(suite=name, question_id=row["id"], corpus=str(root),
                                question=row["question"], response=verdict["answer"],
                                citations=" | ".join(sources), reviewer="", review_date="",
                                answerable="", correct="", complete="", all_claims_supported="",
                                comments="", adjudication=""))
    Random(5).shuffle(records)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output")
    args = parser.parse_args()
    rows = worksheet()
    with open(args.output, "x", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
