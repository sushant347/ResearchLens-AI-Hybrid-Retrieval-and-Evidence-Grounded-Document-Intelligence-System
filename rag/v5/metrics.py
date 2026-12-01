from math import sqrt

import numpy as np


def wilson(k, n):
    if not n:
        return None
    p = k/n
    z = 1.96
    denominator = 1 + z*z/n
    center = (p + z*z/(2*n))/denominator
    width = z*sqrt(p*(1-p)/n + z*z/(4*n*n))/denominator
    return dict(count=k, total=n, rate=p, low=max(0, center-width), high=min(1, center+width))


def metrics(rows, key):
    supported = [r for r in rows if r["answerable"]]
    negatives = [r for r in rows if not r["answerable"]]
    paraphrase = [r for r in supported if r["category"] == "paraphrase"]
    def count(group, condition):
        return wilson(sum(condition(r[key]) for r in group), len(group))

    return dict(grounded=count(supported, lambda v:v["grounded"]),
                paraphrase=count(paraphrase, lambda v:v["grounded"]),
                unsupported=count(negatives, lambda v:v["accepted"]),
                rejected=count(supported, lambda v:not v["accepted"]),
                insufficient=count(supported, lambda v:v["accepted"] and not v["grounded"]))


def summarize(rows, profiles):
    summary = {p:metrics(rows, p) for p in profiles}
    summary["retrieval"] = {m:float(np.mean([r["retrieval"][m] for r in rows if r["answerable"]]))
                            for m in ("hit","recall","rr","complete")}
    summary["categories"] = {c:metrics([r for r in rows if r["category"]==c], "full")
                             for c in sorted({r["category"] for r in rows})}
    summary["timings_ms"] = {key:np.percentile([r["timing"][key] for r in rows], [50,95]).tolist()
                             for key in rows[0]["timing"]}
    return summary
