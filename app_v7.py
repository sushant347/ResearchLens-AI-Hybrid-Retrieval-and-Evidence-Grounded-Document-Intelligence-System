"""Opt-in Week 7 extractive CLI."""

import argparse
import json
from pathlib import Path

from evaluate_v7 import selected, window
from rag.v2.documents import load_corpus
from rag.v5.answerability import Answerability
from rag.v5.baseline import retrieve
from rag.v5.verifier import extract
from rag.v7.bundle import answer
from rag.v7.hierarchy import ContextIndex


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--question", required=True)
    parser.add_argument("--trace", action="store_true")
    args = parser.parse_args()
    cfg = selected()
    pages, _, issues = load_corpus(args.data, True, "eng", 200)
    if issues:
        parser.error(str(issues))
    case = {
        "id": "cli",
        "split": "interactive",
        "question": args.question,
        "required_evidence": [],
    }
    try:
        index = ContextIndex(pages, args.data)
        _, row, hits, _ = next(retrieve(args.data, [case]))
        chunks = window(hits, {(p.source, p.page): p for p in pages}, cfg["radius"])
        trace = extract(Answerability(), args.question, chunks, 256)
        result = answer(args.question, index, chunks, trace, cfg["margin"])
    except (RuntimeError, OSError, ValueError) as exc:
        print("Insufficient evidence.", exc)
        return
    if result["accepted"]:
        print(result["answer"])
        if result["derived"]:
            print(result["calculation"], *result["operands"])
        for i, evidence in enumerate(result["evidence"], 1):
            parent = evidence.get("parent", {})
            print(
                f"[S{i}]",
                evidence["id"],
                parent.get("id", ""),
                parent.get("original", ""),
                evidence.get("caption", ""),
                evidence.get("header", ""),
                evidence.get("original", evidence.get("text")),
            )
    else:
        print("Insufficient evidence.", result["reason"])
    if args.trace:
        print(
            json.dumps(
                {"result": result, "trace": trace, "ranking": row["ranking"]}, indent=2
            )
        )


if __name__ == "__main__":
    main()
