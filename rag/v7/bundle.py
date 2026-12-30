"""Complete two-slot answers. All subject inheritance stays inside a section."""

import re
from dataclasses import asdict, replace

from rag.v6.links import reject, resolve, slots, words
from rag.v6.pipeline import ids_in, predict

LIMIT = 480
VERSION = re.compile(r"\b(?:edition|version|revision)\s+[\w.-]+", re.IGNORECASE)
DEFINITION = re.compile(
    r"(.{1,64}?) (?:means|refers to|is defined as) (.+)", re.IGNORECASE
)
ALIAS = re.compile(r"([\w -]+) \(also called ([\w -]+)\)", re.IGNORECASE)
FIELD = re.compile(r"(?:Its )?([\w -]{1,48}?)(?: is |: )(.+)", re.IGNORECASE)


def narrative(records):
    subject = None
    for r in records:
        if r.block == "heading":
            subject = r
            continue
        if r.block != "paragraph" or r.status != "native" or len(r.original) > LIMIT:
            subject = None
            continue
        line = r.original.rstrip(".")
        if re.fullmatch(r"[\w -]{1,48} \(also called [\w -]+\)", line, re.IGNORECASE):
            subject = r
            continue
        if match := DEFINITION.fullmatch(line):
            yield (
                replace(r, subject=match[1], relation="definition", value=match[2]),
                None,
            )
            subject = None
            continue
        if (
            subject
            and subject.source == r.source
            and subject.page == r.page
            and r.end - subject.start <= LIMIT
        ):
            alias = ALIAS.fullmatch(subject.original.rstrip("."))
            if match := FIELD.fullmatch(line):
                names = alias.groups() if alias else (subject.section[-1],)
                for name in names:
                    yield (
                        replace(r, subject=name, relation=match[1], value=match[2]),
                        subject,
                    )
                if alias:
                    subject = None
                continue
        subject = None


def query_terms(q):
    return words(
        re.sub(r"(?i)^what does (.+) mean$", r"definition of \1", q.strip(" ?"))
    )


def contextual(slot, facts, chunks):
    wanted = query_terms(slot)
    options = []
    related = False
    for fact, parent in facts:
        name = words(fact.subject)
        if not name or not set(name) <= set(wanted):
            continue
        related = True
        relation = words(fact.relation)
        bare_definition = (
            fact.relation == "definition"
            and wanted == name
            and re.match(r"^what is\b", slot, re.IGNORECASE)
        )
        if not bare_definition and wanted not in (name + relation, relation + name):
            continue
        options.append((fact, parent))
    if not options:
        return reject("RELATION_MISMATCH") if related else None
    if len(options) != 1:
        return reject("AMBIGUOUS_SUBJECT")
    fact, parent = options[0]
    if not ids_in(chunks, [fact]):
        return reject("MISSING_CONTEXT")
    evidence = dict(asdict(fact), id=fact.id, slot=slot)
    if parent:
        evidence["parent"] = dict(asdict(parent), id=parent.id)
    return {
        "accepted": True,
        "answer": fact.value,
        "reason": "EXPLICIT_SCOPE",
        "evidence": [evidence],
        "derived": False,
    }


def version(evidence):
    return tuple(
        v.casefold()
        for part in (*evidence["section"], evidence["caption"])
        for v in VERSION.findall(part)
    )


def answer(question, index, chunks, trace, margin, level=5):
    if trace["error"]:
        raise RuntimeError(trace["error"])
    queries, comparison = slots(question)
    if len(queries) > 2:
        return reject("LINK_LIMIT")
    if any(
        c.source == src and c.page == page and c.start < end and c.end > start
        for src, page, start, end in index.uncertain
        for c in chunks
    ):
        return reject("UNCERTAIN_HEADER")
    tokens = set(words(question))
    if any(words(r.subject) and set(words(r.subject)) <= tokens for r in index.cells):
        decision = resolve(
            question, index.cells, ids_in(chunks, index.cells), level >= 5
        )
        if decision["accepted"] and len(decision["evidence"]) > 1:
            a, b = decision["evidence"]
            if version(a) != version(b):
                return reject("VERSION_MISMATCH")
            if comparison and (
                a["id"] == b["id"]
                or a["section"] != b["section"]
                and not all(
                    any(set(words(s)) <= tokens for s in ev["section"]) for ev in (a, b)
                )
            ):
                return reject("SCOPE_MISMATCH")
        return decision
    if level >= 4:
        results = [contextual(slot, index.facts, chunks) for slot in queries]
        if any(results):
            if comparison or len(results) > 1 and level < 5:
                return reject("LINK_LIMIT")
            if any(not r or not r["accepted"] for r in results):
                return next(
                    (r for r in results if r and not r["accepted"]),
                    reject("MISSING_SLOT"),
                )
            evidence = [r["evidence"][0] for r in results]
            if len({version(e) for e in evidence}) > 1:
                return reject("VERSION_MISMATCH")
            return {
                "accepted": True,
                "answer": " | ".join(r["answer"] for r in results),
                "evidence": evidence,
                "reason": "SUPPORTED",
                "derived": False,
            }
    verdict = predict(
        question, index, chunks, trace, margin, ids_in(chunks, index.cells)
    )
    if verdict["accepted"] and any(
        re.search(
            r"\b(?:only if|only when|unless|except|excluding)\b",
            e.get("text", ""),
            re.IGNORECASE,
        )
        for e in verdict["evidence"]
    ):
        return reject("UNRESOLVED_CONDITION")
    return verdict
