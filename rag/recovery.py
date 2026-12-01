"""Contextual fallback for the frozen Week 5 verifier."""
import re
from time import perf_counter

from rag.v4.evidence import NEGATION, NUMBER, YES_NO, sentences, terms, verify
from rag.v5.verifier import decide, locate, normalize, result

COLOR = re.compile(r"\b(colou?r|hue|shade)\b", re.I)
PIGMENT = re.compile(
    r"\b(?:red|blue|green|brown|white|black|grey|gray|yellow|orange|pink|purple|"
    r"violet|navy|teal|burgundy|gold|silver|maroon|indigo|turquoise|beige)\b", re.I)
PERMISSION = re.compile(r"\b(?:allows?|permits?)\s+(?=\w+ing\b|photography\b)", re.I)
COMPOUND = re.compile(r"\b(?:but|whereas|while|except|unless|only if|and|or)\b|;", re.I)
NUMERALS = "zero one two three four five six seven eight nine ten eleven twelve".split()


def contextual(text):
    text = normalize(text)
    for pattern, value in [
        (r"\b(?:looks? after|supervises?)\b", "manages"),
        (r"\btrainees?\b", "apprentice"),
        (r"\b(?:scheduled|schedules)\b", "schedule"),
        (r"\b(?:leaves?|departs?)\b", "depart"),
        (r"\bboat\b", "ferry"),
        (r"\b(?:at night|night team)\b", "night"),
        (r"\b(?:leads?|in charge)\b", "manage"),
    ]:
        text = re.sub(pattern, value, text, flags=re.I)
    return re.sub(r"\b(" + "|".join(NUMERALS) + r")(?= (?:hours?|minutes?|days?)\b)",
                  lambda m: str(NUMERALS.index(m[0].lower())), text, flags=re.I)


def facts(chunks):
    for chunk in chunks:
        offset = 0
        for line in sentences(chunk.text):
            pos = chunk.text.index(line, offset)
            offset = pos + len(line)
            yield chunk, line, pos, offset


def permission(question, chunks):
    query = PERMISSION.sub("allow ", question)
    matches = []
    for chunk, line, pos, end in facts(chunks):
        if COMPOUND.search(line) or not PERMISSION.search(line):
            continue
        statement = PERMISSION.sub("allow ", line)
        verdict = verify(query, [(chunk.id, statement)])
        if verdict.supported:
            matches.append((locate(chunk, pos, end), verdict.yes_no))
    if len({value for _, value in matches}) == 1:
        return matches[0]
    return None, "conflict" if matches else "missing_proposition"


def color_value(question, line):
    parts = re.split(r"\s+(?:is|was|are|were)\s+", line, maxsplit=1, flags=re.I)
    if len(parts) != 2:
        return None
    subject, value = parts
    wanted = terms(COLOR.sub("", question))
    if wanted and wanted == terms(subject) and not NEGATION.search(line):
        return PIGMENT.search(value)
    return None


def compatible(question, line, answer):
    if COMPOUND.search(line) or NEGATION.search(line):
        return False
    if COLOR.search(question):
        color = color_value(question, line)
        return bool(color and color[0].lower() in answer.lower())
    query, statement = contextual(question), contextual(line)
    if re.match(r"^how many\b", query, re.I):
        statement = re.sub(r"(\d+) (?:storage|covered|indoor|outdoor) (\w+s)\b",
                           r"\1 \2", statement, flags=re.I)
    if re.match(r"^how big\b", query, re.I):
        if not re.search(r"\d+\s*(?:cm|mm|meters?|inches|feet)\b", answer, re.I):
            return False
        query = re.sub(r"^how big", "what", query, flags=re.I)
    if re.match(r"^when\b", query, re.I) and re.search(r"\d+:\d+", answer):
        query = re.sub("^when", "what time", query, flags=re.I)
    if re.match(r"^how long\b", query, re.I):
        if not re.search(r"\d+\s+(?:hours?|minutes?|days?|weeks?|years?)\b",
                         contextual(answer), re.I):
            return False
    if re.match(r"^who\b", query, re.I) and not re.search(r"\b[A-Z]\w+ [A-Z]\w+", answer):
        return False
    if len(re.findall(NUMBER, statement)) > 1 and not re.search(r"\b(time|date|when)\b", query, re.I):
        return False
    return verify(query, [("line", statement)]).supported


def fallback(question, candidates, chunks, margin):
    if YES_NO.match(question):
        if PERMISSION.search(question):
            return permission(question, chunks)
        return None, "missing_proposition"
    if COLOR.search(question):
        values = {m[0].lower() for _, line, _, _ in facts(chunks)
                  if (m := color_value(question, line))}
        if len(values) > 1:
            return None, "conflict"
    checked = verify(contextual(question), [(c.id, contextual(c.text)) for c in chunks])
    if checked.reason == "conflicting_evidence":
        return None, "conflict"
    for chunk, line, pos, end in facts(chunks):
        for p in candidates:
            if p["chunk"] != chunk.id or not pos <= p["start"] < p["end"] <= end:
                continue
            if p["margin"] < margin:
                continue
            if compatible(question, line, p["text"]):
                return locate(chunk, pos, end), None
            if re.match(r"^(it|its)\b", line, re.I):
                span = locate(chunk, pos, end)
                if compatible(question, span["text"], p["text"]):
                    return span, None
    return None, "no_bound_span"


def recover(trace, chunks, margin):
    start = perf_counter()
    if trace["error"]:
        return result([], "qa_unavailable", start)
    spans, polarities = [], []
    for question, candidates in zip(trace["slots"], trace["candidates"]):
        slot = dict(trace, slots=[question], candidates=[candidates])
        old = decide(slot, chunks, margin)
        if old["reason"] == "conflict":
            return result([], "conflict", start)
        if old["accepted"] and not COLOR.search(question) and not PERMISSION.search(question):
            span = old["spans"][0]
            polarity = old["answer"].split(".")[0] if YES_NO.match(question) else None
        else:
            span, polarity = fallback(question, candidates, chunks, margin)
            if not span:
                return result([], polarity, start)
        spans.append(span)
        polarities.append(polarity)
    return result(spans, "supported", start, polarities)
