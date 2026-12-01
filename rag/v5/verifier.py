"""Experimental evidence checks. Only the full mode enforces all slots."""
import re
from time import perf_counter

from rag.v4.evidence import NUMBER, YES_NO, parts, sentences, verify


def normalize(text):
    changes = {
        r"\b(?:is in charge of|oversees|is responsible for)\b": "manages",
        r"\b(?:loan period|borrowed|borrow)\b": "loan",
        r"\b(?:carries|carry)\b": "holds",
        r"\b(?:fare|ticket price)\b": "ticket cost",
        r"\b(?:skipper|captain)\b": "captain",
        r"\b(?:individual|bound|separate|secure|available)\b": "",
        r"\b(?:duration|length) of\b": "how long",
        r"\b(?:expires|expire|expiration)\b": "expire",
    }
    for pattern, replacement in changes.items():
        text = re.sub(pattern, replacement, text, flags=re.I)
    return " ".join(text.split())


def locate(chunk, start, end):
    offset = 0
    previous = None
    for line in sentences(chunk.text):
        pos = chunk.text.index(line, offset)
        finish = pos + len(line)
        if pos <= start < end <= finish:
            if previous is not None and re.match(r"^(it|its|they|their)\b", line, re.I):
                pos = previous
            return dict(chunk=chunk.id, source=chunk.source, page=chunk.page,
                        start=pos, end=finish, text=chunk.text[pos:finish],
                        evidence_id=f"{chunk.source}:p{chunk.page}:{chunk.start+pos}-{chunk.start+finish}")
        previous, offset = pos, finish
    return None


def extract(model, question, chunks, budget):
    start = perf_counter()
    slots = parts(question)
    parsed = perf_counter()
    try:
        candidates = [model.predict(q, chunks, budget) for q in slots]
        error = None
    except (ValueError, RuntimeError, OSError) as exc:
        error = f"{type(exc).__name__}: {exc}"
        candidates = []
    return dict(slots=slots, candidates=candidates, error=error,
                parse_ms=(parsed-start)*1000, qa_ms=(perf_counter()-parsed)*1000)


def result(spans, reason, start, polarities=()):
    answer = "\n".join(f"{prefix + '. ' if prefix else ''}{s['text']} [S{i}]"
                       for i, (prefix, s) in enumerate(zip(polarities, spans), 1))
    return dict(accepted=bool(answer), reason=reason, spans=spans, answer=answer,
                verify_ms=(perf_counter()-start)*1000)


def decide(trace, chunks, margin, mode="full"):
    start = perf_counter()
    if trace["error"]:
        return result([], "qa_unavailable", start)
    by_id = {c.id:c for c in chunks}
    contextual = mode in ("context", "full")
    transform = normalize if contextual else str
    selected, polarities = [], []
    for question, predictions in zip(trace["slots"], trace["candidates"]):
        query = transform(question)
        binary = YES_NO.match(query)
        if mode == "full":
            global_check = verify(query, [(c.id, transform(c.text)) for c in chunks])
            if global_check.reason == "conflicting_evidence":
                return result([], "conflict", start)
        reason = "below_margin"
        for prediction in predictions:
            chunk = by_id[prediction["chunk"]]
            span = locate(chunk, prediction["start"], prediction["end"])
            if not span:
                reason = "span_boundary"
                continue
            if mode != "qa" and binary:
                continue
            if prediction["margin"] < margin:
                continue
            if mode != "qa":
                evidence = transform(span["text"])
                check = verify(query, [(chunk.id, evidence)])
                if not check.supported:
                    reason = check.reason
                    continue
                if contextual and (re.search(r"\b(?:but|whereas|while)\b|;", evidence, re.I)
                                   or len(re.findall(NUMBER, evidence)) > 1
                                   and not re.search(r"\b(?:when|date|time)\b", query, re.I)):
                    reason = "ambiguous_binding"
                    continue
            selected.append(span)
            polarities.append(None)
            break
        else:
            if binary and mode == "full" and global_check.supported:
                # Extractive SQuAD cannot predict a yes/no token absent from the passage.
                matches = []
                for c in chunks:
                    cursor = 0
                    for line in sentences(c.text):
                        pos = c.text.index(line, cursor)
                        cursor = pos + len(line)
                        check = verify(query, [(c.id, normalize(line))])
                        if check.supported:
                            matches.append((check.yes_no, locate(c, pos, cursor)))
                if len({v for v, _ in matches}) == 1 and matches[0][1]:
                    polarity, span = matches[0]
                    selected.append(span)
                    polarities.append(polarity)
                    continue
                reason = "conflict"
            if mode != "full" and selected:
                break
            return result([], reason, start)
    return result(selected, "supported", start, polarities)
