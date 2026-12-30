"""Run frozen Week 7 controls on new development data or replay a single suite."""

import argparse
from pathlib import Path

from evaluate_consensus import CONFIG, Corpus, Readers, evaluate, hashes, suites
from evaluate_v6 import counts
from rag.v5.baseline import digest, read, save


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("suite")
    p.add_argument("output", type=Path)
    args = p.parse_args()
    cfg = read(CONFIG)
    if cfg["files"] != hashes():
        p.error("Week 7 freeze changed")
    dev = args.suite == "dev"
    if dev:
        path = Path("data/eval/week08_dev.json")
        root = "data/week08_dev"
        cases = read(path)
    else:
        _, root, path, cases = next(x for x in suites(False) if x[0] == args.suite)
    args.output.mkdir(parents=True, exist_ok=False)
    corpus = Corpus(root, Readers())
    rows = evaluate(corpus, cases, [cfg["margin"]], dev)
    keys = ["base", str(cfg["margin"])] + ([] if dev else ["oracle"])
    result = {
        "corpus": corpus.files,
        "labels": digest(path),
        "metadata": cfg,
        "summary": {k: counts(rows, k) for k in keys},
        "rows": rows,
    }
    save(args.output / (args.suite + ".json"), result)


if __name__ == "__main__":
    main()
