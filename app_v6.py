"""Ask one question against the frozen experimental structural profile."""

import argparse
import json
from pathlib import Path

from evaluate_v6 import frozen
from rag.v2.documents import load_corpus
from rag.v5.answerability import Answerability
from rag.v5.baseline import retrieve
from rag.v6.pipeline import run
from rag.v6.structure import StructuralIndex


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--question", required=True)
    parser.add_argument("--trace", action="store_true")
    args = parser.parse_args()
    config = frozen()
    pages, _, issues = load_corpus(args.data, True, "eng", 200)
    if issues:
        parser.error(f"Cannot establish complete corpus: {issues}")
    index = StructuralIndex(pages, args.data)
    case = {
        "id": "cli",
        "split": "interactive",
        "question": args.question,
        "required_evidence": [],
    }
    try:
        _, row, hits, _ = next(retrieve(args.data, [case]))
        output = run(
            args.question,
            index,
            {(p.source, p.page): p for p in pages},
            hits,
            Answerability(),
            config["margin"],
        )
    except (OSError, ValueError, RuntimeError) as error:
        print(f"Insufficient evidence. {error}")
        return
    result = output["result"]
    if not result["accepted"]:
        print("Insufficient evidence.", result["reason"])
    else:
        print(result["answer"])
        if result.get("derived"):
            print("First minus second", *result["operands"])
        for i, evidence in enumerate(result["evidence"], 1):
            print(
                f"[S{i}]",
                evidence["id"],
                evidence.get("caption", ""),
                evidence.get("header", ""),
                evidence.get("original", evidence.get("text")),
            )
    if args.trace:
        print(json.dumps(dict(output, ranking=row["ranking"]), indent=2))


if __name__ == "__main__":
    main()
