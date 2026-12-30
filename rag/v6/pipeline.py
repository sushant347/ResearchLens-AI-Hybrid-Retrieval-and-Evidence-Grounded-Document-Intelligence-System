"""Bounded experimental retrieval and fact extraction."""

from dataclasses import replace
from time import perf_counter

from rag.recovery import recover
from rag.v4.evidence import YES_NO
from rag.v5.verifier import extract

from .links import reject, resolve, words


def expand(chunks, pages, limit=3):
    expanded = []
    for chunk in chunks[:limit]:
        page = pages[chunk.source, chunk.page]
        start = max(0, chunk.start - 240)
        end = min(len(page.text), chunk.end + 240)
        expanded.append(replace(chunk, start=start, end=end, text=page.text[start:end]))
    return expanded


def ids_in(chunks, cells):
    return {
        r.id
        for r in cells
        if any(
            c.source == r.source
            and c.page == r.page
            and c.start <= r.start
            and r.end <= c.end
            for c in chunks
        )
    }


def short_answer(trace, chunks, margin):
    verdict = recover(trace, chunks, margin)
    if not verdict["accepted"]:
        return reject(verdict["reason"])
    answers, evidence = [], []
    by_id = {c.id: c for c in chunks}
    for query, choices, span in zip(
        trace["slots"], trace["candidates"], verdict["spans"]
    ):
        chunk = by_id[span["chunk"]]
        if "|" in span["text"]:
            return reject("UNVERIFIED_TABLE")
        if YES_NO.match(query):
            if len(trace["slots"]) != 1:
                return reject("AMBIGUOUS_POLARITY")
            answer = verdict["answer"].split(".")[0]
        else:
            choice = next(
                (
                    p
                    for p in choices
                    if p["chunk"] == chunk.id
                    and p["margin"] >= margin
                    and span["start"] <= p["start"] < p["end"] <= span["end"]
                ),
                None,
            )
            if not choice:
                return reject("NO_SPAN")
            answer = choice["text"]
            if (
                choice["start"]
                and chunk.text[choice["start"] - 1] in "+-"
                and answer[:1].isdigit()
            ):
                answer = chunk.text[choice["start"] - 1] + answer
        answers.append(answer)
        evidence.append(
            dict(
                span,
                id=span["evidence_id"],
                sha256=chunk.sha256,
                start=chunk.start + span["start"],
                end=chunk.start + span["end"],
            )
        )
    return {
        "answer": " | ".join(answers),
        "evidence": evidence,
        "reason": "SUPPORTED",
        "accepted": True,
        "derived": False,
    }


def predict(question, index, chunks, trace, margin, candidates, compose=True):
    if trace["error"]:
        raise RuntimeError(trace["error"])
    tokens = set(words(question))
    relevant = any(
        set(words(c.subject)) <= tokens and words(c.subject) for c in index.cells
    )
    if relevant:
        return resolve(question, index.cells, candidates, compose)
    return short_answer(trace, chunks, margin)


def run(question, index, pages, chunks, model, margin):
    start = perf_counter()
    ranked = index.search(question)
    expanded = expand(chunks, pages)
    candidates = ids_in(expanded, index.cells)
    trace = extract(model, question, expanded, 256)
    verdict = predict(question, index, expanded, trace, margin, candidates)
    return {
        "result": verdict,
        "trace": trace,
        "structural_ranks": [(r.id, s) for r, s in ranked],
        "elapsed_ms": (perf_counter() - start) * 1000,
    }
