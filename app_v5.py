"""Run one experimental extractive question with the frozen Week 5 profile."""
import argparse
import json
from pathlib import Path

from evaluate_v5 import FROZEN, code_hashes
from evaluate_recovery import selected
from rag.generation import ABSTAIN
from rag.recovery import recover
from rag.v5.answerability import Answerability
from rag.v5.baseline import read, retrieve
from rag.v5.claims import validate_response
from rag.v5.verifier import decide, extract


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--question", required=True)
    parser.add_argument("--trace", action="store_true")
    parser.add_argument("--recovery", action="store_true",
                        help="Use the separately calibrated contextual verifier")
    args = parser.parse_args()
    config = read(FROZEN)
    if config["protocol"]["code"] != code_hashes():
        parser.error("Frozen verifier files have changed")
    case = dict(id="cli", split="interactive", question=args.question, required_evidence=[])
    try:
        model = Answerability()
        _, row, chunks, _ = next(retrieve(args.data, [case]))
        trace = extract(model, args.question, chunks, config["budget"])
        if args.recovery:
            verdict = recover(trace, chunks, selected()["margin"])
        else:
            verdict = decide(trace, chunks, config["margin"])
    except (OSError, RuntimeError, ValueError) as error:
        print(ABSTAIN)
        print(f"Unavailable: {error}")
        return
    print(validate_response(verdict)[0])
    for i, span in enumerate(verdict["spans"], 1):
        print(f"[S{i}] {span['evidence_id']}")
    if args.trace:
        print(json.dumps(dict(ranking=row["ranking"], trace=trace, verdict=verdict), indent=2))


if __name__ == "__main__":
    main()
