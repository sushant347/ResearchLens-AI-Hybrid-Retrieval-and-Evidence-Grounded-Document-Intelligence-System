"""Calibrate on new development examples and replay exposed evidence sets."""
import argparse
import hashlib
import subprocess
from pathlib import Path

from evaluate_v5 import FROZEN, ROOT, code_hashes, validate_inputs
from rag.recovery import recover
from rag.v5.answerability import Answerability
from rag.v5.baseline import covers, read, references, retrieve, save
from rag.v5.claims import validate_response
from rag.v5.metrics import summarize
from rag.v5.verifier import decide, extract

OUT = ROOT / "recovery"
CONFIG = Path("configs/week05_recovery.json")
DEV = Path("data/week05_recovery")
LABELS = Path("data/eval/week05_recovery.json")


def fingerprint():
    paths = [FROZEN, Path("rag/recovery.py"), Path("evaluate_recovery.py"), LABELS,
             *sorted(DEV.iterdir())]
    return {p.as_posix(): hashlib.sha256(p.read_text(encoding="utf8").encode()).hexdigest()
            for p in paths}


def selected():
    config = read(CONFIG)
    if config["inputs"] != fingerprint() or config["margin"] != -min(config["eligible"])[1]:
        raise ValueError("Recovery inputs or selection changed")
    return config


def grade(case, verdict):
    expected = case.get("expected_answer")
    answer, validation = validate_response(verdict)
    grounded = covers(verdict["spans"], case["required_evidence"])
    if expected in ("Yes", "No"):
        grounded = grounded and answer.startswith(expected + ".")
    return dict(verdict, answer=answer, validation=validation, grounded=grounded)


def compare(model, root, cases, margins):
    groups = {m: [] for m in margins}
    for case, base, hits, oracle in retrieve(root, cases):
        trace = extract(model, case["question"], hits, 256)
        direct = extract(model, case["question"], oracle, 256) if oracle else trace
        if trace["error"] or direct["error"]:
            raise RuntimeError(trace["error"] or direct["error"])
        previous = grade(case, decide(trace, hits, 6))
        for margin in margins:
            full = grade(case, recover(trace, hits, margin))
            gold = grade(case, recover(direct, oracle or hits, margin))
            timing = dict(retrieval=base["retrieval_ms"], parse=trace["parse_ms"],
                          qa=trace["qa_ms"], verify=full["verify_ms"])
            timing["total"] = sum(timing.values())
            groups[margin].append(dict(base, previous=previous, full=full, oracle=gold,
                                       trace=trace, oracle_trace=direct, timing=timing))
    return groups


def report(name, rows, metadata):
    summary = summarize(rows, ("previous", "full", "oracle"))
    save(OUT / f"{name}.json", dict(metadata=metadata, summary=summary, rows=rows))
    print(name, {key: value["count"] for key, value in summary["full"].items() if value},
          "oracle", summary["oracle"]["grounded"]["count"], flush=True)
    return summary["full"]


def suites():
    for split in ("dev", "test"):
        root, cases = validate_inputs(split)
        yield "exposed_" + split, root, cases
    for name, root, _, cases in references():
        yield name, root, cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("calibrate", "replay"))
    args = parser.parse_args()
    frozen = read(FROZEN)
    if code_hashes() != frozen["protocol"]["code"]:
        parser.error("Original verifier files changed")
    config = selected() if args.action == "replay" else None
    model = Answerability()
    metadata = dict(commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                    inputs=fingerprint(), model=frozen["protocol"], load_seconds=model.load_seconds,
                    threads=model.torch.get_num_threads())
    if config:
        margin = config["margin"]
        for name, root, cases in suites():
            rows = compare(model, root, cases, [margin])[margin]
            report(name, rows, dict(metadata, margin=margin))
        return
    eligible = []
    for margin, rows in compare(model, DEV, read(LABELS), [3, 6]).items():
        scores = report(f"development_{margin}", rows, dict(metadata, margin=margin))
        if scores["unsupported"]["rate"] <= .05 and not scores["insufficient"]["count"]:
            eligible.append((-scores["grounded"]["count"], -margin))
    if not eligible:
        raise SystemExit("No eligible profile")
    save(OUT / "selection.json", dict(inputs=fingerprint(), margin=-min(eligible)[1],
                                       eligible=eligible, commit=metadata["commit"]))


if __name__ == "__main__":
    main()
