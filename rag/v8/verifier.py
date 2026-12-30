"""Require the same proof for either reader, including every subquestion."""

from rag.v4.evidence import parts

from .candidate_pool import confirms, suggestions
from .proposition import parse
from .support import proofs


def reject(reason):
    return {"accepted": False, "answer": "", "reason": reason, "evidence": []}


def verify(question, hits, pages, cells, pool, profile, margin):
    queries = parts(question)
    if not 1 <= len(queries) <= 2:
        return reject("MISSING_SLOT")
    if any(
        run["slots"] != queries
        or len(run["candidates"]) != len(queries)
        or run["error"]
        for run in pool.values()
    ):
        return reject("MISSING_SLOT")
    evidence = []
    for i, q in enumerate(queries):
        slot = parse(q)
        if not slot:
            return reject("MISSING_SLOT" if len(queries) > 1 else "RELATION_MISMATCH")
        candidates = suggestions(pool, i, profile, margin)
        matches = []
        reasons = set()
        for hit in hits:
            page = pages.get((hit.source, hit.page))
            for error, span in proofs(slot, hit, page, cells, profile != "E3"):
                if error:
                    reasons.add(error)
                else:
                    matches.append((hit, span))
        if "MISSING_CITATION" in reasons:
            return reject("MISSING_CITATION")
        if "CONTRADICTED" in reasons:
            return reject("CONTRADICTED")
        if len({s["value"].lower() for _, s in matches}) > 1:
            return reject("AMBIGUOUS")
        for hit, span in matches:
            if confirms(hit, span["value_start"], span["value_end"], candidates):
                evidence.append(dict(span, slot=q))
                break
        else:
            if len(queries) > 1:
                return reject("MISSING_SLOT")
            if matches or not hits:
                return reject("NO_CANDIDATE")
            for reason in (
                "UNIT_MISMATCH",
                "TYPE_MISMATCH",
                "ACTION_MISMATCH",
                "RELATION_MISMATCH",
                "SCOPE_MISMATCH",
                "SUBJECT_MISMATCH",
            ):
                if reason in reasons:
                    return reject(reason)
            return reject("NO_CANDIDATE")
    return {
        "accepted": True,
        "answer": " | ".join(e["value"] for e in evidence),
        "reason": "SUPPORTED",
        "evidence": evidence,
        "derived": False,
    }
