"""Reader proposals are untrusted. Preserve chunk-relative coordinates."""

from time import perf_counter

from rag.v4.evidence import parts
from rag.v5.verifier import extract

from .proposition import parse


def discover(readers, question, hits, second=True, diagnostic=False):
    slots = parts(question)
    eligible = bool(slots) and len(slots) <= 2 and all(parse(q) for q in slots)
    results = {}
    for name in ("first", "second"):
        if name == "second" and not second:
            break
        if not eligible and not diagnostic:
            break
        start = perf_counter()
        result = extract(getattr(readers, name), question, hits, 256)
        if result["error"]:
            raise RuntimeError(result["error"])
        result["wall_ms"] = (perf_counter() - start) * 1000
        results[name] = result
    return results


def suggestions(pool, slot_index, profile, margin):
    return [
        p
        for name, run in pool.items()
        if name == "first" or profile == "E5"
        for p in run["candidates"][slot_index]
        if p["margin"] > margin
    ]


def confirms(chunk, begin, end, proposals):
    for p in proposals:
        a, b = p["start"], p["end"]
        if p["chunk"] != chunk.id or not 0 <= a < b <= len(chunk.text):
            continue
        if chunk.text[a:b] != p["text"] or not p["text"].strip():
            continue
        if begin <= chunk.start + a < chunk.start + b <= end and any(
            c.isalnum() for c in p["text"]
        ):
            return True
    return False
