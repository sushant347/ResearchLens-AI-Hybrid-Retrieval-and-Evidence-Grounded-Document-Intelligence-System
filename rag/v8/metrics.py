"""Keep literal strings, cited phrases and unit diagnostics separate."""

import re
from statistics import median

from evaluate_v6 import counts
from evaluate_v7 import score
from rag.v4.evidence import parts


def expected(case):
    value = case.get("expected_answer")
    return " | ".join(value) if isinstance(value, list) else value


def typed(case, prediction):
    label = expected(case)
    if label is None:
        return None
    value = prediction["answer"]
    if value == label:
        return True
    money = re.fullmatch(r"(\d+(?:\.\d+)?) dollars?", value, re.IGNORECASE)
    return bool(
        money
        and money[1] == label
        and prediction["coverage"]
        and any(value in span.get("text", "") for span in prediction["evidence"])
    )


def measure(case, result):
    p = score(case, result)
    label = expected(case)
    p["literal"] = p["answer"] == label if label is not None else None
    p["typed"] = typed(case, p)
    return p


def recall(case, pool):
    label = expected(case)
    if label is None:
        return None
    values = label.split(" | ")

    def matches(names):
        return all(
            any(
                i < len(run["candidates"])
                and any(p["text"].strip() == value for p in run["candidates"][i])
                for name, run in pool.items()
                if name in names
            )
            for i, value in enumerate(values)
        )

    return [matches(["first"]), matches(["second"]), matches(["first", "second"])]


def inject(case, chunks):
    values = expected(case).split(" | ")
    slots = parts(case["question"])
    lists = []
    for value, gold in zip(values, case["required_evidence"], strict=True):
        entries = []
        for chunk in chunks:
            if (
                chunk.source != gold["source"]
                or chunk.page != gold["page"]
                or gold["phrase"] not in chunk.text
            ):
                continue
            start = chunk.text.index(gold["phrase"]) + gold["phrase"].index(value)
            entries.append(
                {
                    "chunk": chunk.id,
                    "start": start,
                    "end": start + len(value),
                    "text": value,
                    "margin": 100,
                }
            )
        lists.append(entries)
    return {"first": {"slots": slots, "candidates": lists, "error": None, "wall_ms": 0}}


def choose(rows, settings):
    scores = []
    for key in settings:
        m = counts(rows, key)
        if m["unsupported"]["count"] or m["insufficient"] or not m["grounded"]["count"]:
            continue
        if any(r[key]["accepted"] and not r[key]["literal"] for r in rows):
            continue
        scores.append(
            (
                m["grounded"]["count"],
                -median(r[key]["ms"] for r in rows),
                int(key[-1]),
                key,
            )
        )
    if not scores:
        raise ValueError("No eligible candidate")
    return max(scores)[-1]
