"""Run frozen BM25 controls, development calibration or a single provisional test."""
import argparse
from importlib.metadata import version
from pathlib import Path
import platform
import subprocess
from time import perf_counter

from rag.embeddings import MODEL_REVISION
from rag.v5.answerability import Answerability, MODEL, REVISION
from rag.v5.baseline import covers, digest, read, references, retrieve, rules, save
from rag.v5.claims import validate_response
from rag.v5.metrics import summarize
from rag.v5.verifier import decide, extract

MANIFEST = Path("data/eval/week05_manifest.json")
FROZEN = Path("configs/week05_frozen.json")
ROOT = Path("artifacts/week05")
MODES = ("qa", "rules_qa", "context", "full")
PROFILES = ("stable_gate", "rules", *MODES, "oracle")


def code_hashes():
    paths = [Path("evaluate_v5.py"), *Path("rag/v5").glob("*.py"),
             Path("requirements-week04-lock.txt"), Path("configs/week04.json")]
    return {p.as_posix():digest(p) for p in paths}


def prediction(case, trace, chunks, margin, mode):
    result = decide(trace, chunks, margin, mode)
    answer, reason = validate_response(result)
    result.update(answer=answer, validation=reason)
    grounded = covers(result["spans"], case["required_evidence"])
    if case.get("expected_answer") in ("Yes", "No"):
        grounded = grounded and answer.startswith(case["expected_answer"]+".")
    result["grounded"] = grounded
    return result


def run(model, data, cases, budget, margins):
    groups = {m:[] for m in margins}
    for case, row, hits, oracle in retrieve(data, cases):
        q, gold = case["question"], case["required_evidence"]
        row["rules"] = rules(q, hits, gold)
        row["stable_gate"] = dict(accepted=row["stable"],
                                  grounded=row["stable"] and bool(row["retrieval"].get("complete")))
        trace = extract(model, q, hits, budget)
        direct = extract(model, q, oracle, budget) if gold else trace
        if trace["error"] or direct["error"]:
            raise RuntimeError(trace["error"] or direct["error"])
        for m in margins:
            record = dict(row, trace=trace, oracle_trace=direct)
            for mode in MODES:
                record[mode] = prediction(case, trace, hits, m, mode)
            record["oracle"] = prediction(case, direct, oracle if gold else hits, m, "full")
            timing = dict(parse=trace["parse_ms"], retrieval=row["retrieval_ms"],
                          qa=trace["qa_ms"], verify=record["full"]["verify_ms"])
            timing["total"] = sum(timing.values())
            timing["rules_total"] = timing["retrieval"] + row["rules"]["ms"]
            record["timing"] = timing
            groups[m].append(record)
    return groups


def export(path, rows, meta):
    summary = summarize(rows, PROFILES)
    save(path, dict(metadata=meta, summary=summary, rows=rows))
    print(path, {k:v["count"] for k,v in summary["full"].items() if v}, flush=True)
    return summary


def validate_inputs(split):
    files = read(MANIFEST)[split]
    benchmark, source, *_ = files
    root = Path(source).parent
    if {p.as_posix() for p in root.iterdir()} != set(files)-{benchmark}:
        raise ValueError("corpus changed")
    if any(digest(path)!=sha for path,sha in files.items()):
        raise ValueError("benchmark changed")
    cases = read(benchmark)
    if any(c["split"] != split for c in cases):
        raise ValueError("split mismatch")
    return root, cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=["dev","test","regression"], required=True)
    args = parser.parse_args()
    protocol = dict(model=MODEL, revision=REVISION, embedding=MODEL_REVISION,
                    manifest=digest(MANIFEST), code=code_hashes(), top_k=3, depth=10)
    if args.split != "dev":
        config = read(FROZEN)
        if config["protocol"] != protocol:
            parser.error("protocol differs from freeze")
        budget, margin = config["budget"], config["margin"]
    if args.split == "test" and (ROOT/"confirmatory/results.json").exists():
        parser.error("test output already exists")
    model = Answerability()
    meta = dict(protocol=protocol, python=platform.python_version(), device="cpu",
                threads=model.torch.get_num_threads(), load_seconds=model.load_seconds,
                commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
                packages={n:version(n) for n in ("torch","transformers","numpy","tokenizers")})
    if args.split == "regression":
        for name, root, labels, cases in references():
            rows = run(model,root,cases,budget,[margin])[margin]
            export(ROOT/f"regression/{name}.json",rows,dict(meta,config=config,dataset=digest(labels)))
        return
    root, cases = validate_inputs(args.split)
    if args.split == "test":
        rows = run(model,root,cases,budget,[margin])[margin]
        export(ROOT/"confirmatory/results.json",rows,dict(meta,config=config))
        return
    choices = []
    for budget in (256,384):
        for margin, rows in run(model,root,cases,budget,[0,3,6]).items():
            summary = export(ROOT/f"dev/{budget}-{margin}.json", rows,
                             dict(meta,budget=budget,margin=margin))
            full = summary["full"]
            if full["unsupported"]["rate"] <= .05:
                choices.append((-full["grounded"]["count"], full["unsupported"]["count"],
                                budget, -margin))
    if not choices:
        raise SystemExit("NO-GO: no eligible config")
    _, _, budget, negative = min(choices)
    save(ROOT/"selection.json", dict(protocol=protocol,budget=budget,margin=-negative,
                                     selection_commit=meta["commit"], eligible=sorted(choices)))


if __name__ == "__main__":
    main()
