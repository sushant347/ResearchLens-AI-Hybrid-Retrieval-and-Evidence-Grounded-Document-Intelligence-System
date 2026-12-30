"""Resolve at most two explicit, independently scoped facts."""

import re
from dataclasses import asdict
from decimal import Decimal

from rag.v3.sparse import tokenize

IGNORE = {
    "what",
    "which",
    "is",
    "are",
    "the",
    "for",
    "of",
    "in",
    "at",
    "under",
    "please",
}
ALIASES = {
    "highest": "maximum",
    "lowest": "minimum",
    "max": "maximum",
    "min": "minimum",
    "mass": "weight",
    "colour": "color",
    "hue": "color",
}
QUANTITY = re.compile(r"([+-]?\d+(?:\.\d+)?)\s*([a-zA-Z%°/]+)?")


def words(text):
    return [ALIASES.get(w, w) for w in tokenize(text) if w not in IGNORE]


def slots(question):
    text = question.strip(" ?")
    comparison = re.match(
        r"^(?:compare|difference between|what is the difference between) ",
        text,
        re.IGNORECASE,
    )
    if comparison:
        return re.split(
            r"\s+(?:and|with|versus)\s+", text[comparison.end() :], flags=re.IGNORECASE
        ), True
    return re.split(
        r"\s+and\s+(?=what|which|who|when|how)", text, flags=re.IGNORECASE
    ), False


def match(slot, record):
    if record.status == "pdf_grid":
        for ref in re.findall(r"\b[A-Z]{2,}\s+\d+(?:-\d+)?\b", slot):
            if ref.lower().replace(" ", "-") + ".pdf" != record.source.lower():
                return False
            slot = slot.replace(ref, "")
        for table in re.findall(r"(?i)\btable \d+\b", slot):
            if not record.caption.lower().startswith(
                table.lower() + "."
            ) and not record.caption.lower().startswith(table.lower() + ":"):
                return False
            slot = slot.replace(table, "")
        slot = re.sub(r"(?i)\b(?:how many|does|assign|to|list)\b", "", slot)
        slot = re.sub(r"(?i)\bnumber of\b", "", slot)
    subject = words(record.subject)
    relation = words(re.sub(r"(?i)^number of ", "", record.relation))
    query = words(slot)
    if not subject or not relation:
        return False
    # Consume full phrases. Unmatched qualifiers must never disappear.
    for phrase in (subject, relation):
        for i in range(len(query)):
            if query[i : i + len(phrase)] == phrase:
                del query[i : i + len(phrase)]
                break
        else:
            return False
    if record.status == "pdf_grid" and query:
        return all(w in words(record.caption) for w in query)
    return not query or any(query == words(section) for section in record.section)


def value(record):
    number = QUANTITY.fullmatch(record.value)
    if number:
        unit = number[2] or record.unit
        if number[2] and record.unit and number[2] != record.unit:
            return None
        return f"{number[1]} {unit}".strip()
    if record.unit or record.value.casefold() in {
        "unknown",
        "n/a",
        "na",
        "-",
        "pending",
    }:
        return None
    return record.value


def reject(reason, links=()):
    return {"accepted": False, "reason": reason, "answer": "", "evidence": list(links)}


def resolve(question, pool, candidates, compose=True):
    queries, comparison = slots(question)
    if (
        len(queries) > 2
        or (comparison and len(queries) != 2)
        or (len(queries) > 1 and not compose)
    ):
        return reject("MISSING_SLOT")
    selected, answers = [], []
    for slot in queries:
        matches = [r for r in pool if r.block == "cell" and match(slot, r)]
        if not matches:
            return reject("SCOPE_OR_RELATION_MISMATCH", selected)
        if len({(r.source, r.section, r.caption, value(r)) for r in matches}) != 1:
            return reject("CONFLICT", [asdict(r) for r in matches[:3]])
        record = next((r for r in matches if r.id in candidates), None)
        if record is None:
            return reject("MISSING_SLOT", selected)
        answer = value(record)
        if not answer:
            return reject("UNIT_OR_VALUE_AMBIGUOUS", selected)
        selected.append(dict(asdict(record), id=record.id, slot=slot))
        answers.append(answer)
    if comparison:
        left, right = [QUANTITY.fullmatch(a) for a in answers]
        if not left or not right or not left[2] or left[2] != right[2]:
            return reject("UNIT_MISMATCH", selected)
        if words(selected[0]["relation"]) != words(selected[1]["relation"]):
            return reject("RELATION_MISMATCH", selected)
        delta = Decimal(left[1]) - Decimal(right[1])
        answer = f"{delta} {left[2]}"
    else:
        answer = " | ".join(answers)
    return {
        "accepted": True,
        "reason": "SUPPORTED",
        "answer": answer,
        "evidence": selected,
        "operands": answers,
        "derived": comparison,
        "calculation": "first minus second" if comparison else None,
    }
