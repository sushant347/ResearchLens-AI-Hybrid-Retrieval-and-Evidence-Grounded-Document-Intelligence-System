"""Construct proofs from complete clauses and simple explicit table headers."""

import re

from .proposition import ACTIONS, TYPES, mismatch


def bind(slot, line, context):
    scope = ""
    if prefix := re.match(
        r"In ((?:revision|version|section) [\w-]+), ", line, re.IGNORECASE
    ):
        scope = prefix[1].lower()
        line = line[prefix.end() :]
    if scope != slot.scope or (scope and not context):
        return "SCOPE_MISMATCH", None
    subject = re.escape(slot.subject)
    if not re.search(r"(?<![\w-])" + subject + r"(?![\w-])", line, re.IGNORECASE):
        return "SUBJECT_MISMATCH", None
    if re.search(
        r"\b(?:no|not|never|unless|except|if|only|may|prohibited|neither|without)\b",
        line,
        re.IGNORECASE,
    ):
        return "CONTRADICTED", None
    obj = r"(?:the )?" + subject
    patterns = [
        (r"(?P<v>.+?) (?P<r>" + ACTIONS + r") " + obj, None),
        (
            r"(?:the )?(?P<r>" + "|".join(TYPES) + r") of " + obj + r" is (?P<v>.+)",
            None,
        ),
        (obj + r" runs (?P<v>.+)", "frequency"),
        (obj + r" permits (?P<v>.+)", "permit"),
        (obj + r" prohibits (?P<v>.+)", "prohibit"),
    ]
    if context:
        patterns.extend(
            [
                (
                    obj
                    + r" was (?P<r>installed|calibrated|repaired|inspected) by (?P<v>.+)",
                    None,
                ),
                (obj + r" weighs (?P<v>.+)", "weight"),
                (obj + r" uses (?P<v>.+) of water", "volume"),
            ]
        )
    for pattern, relation in patterns:
        if m := re.fullmatch(pattern + r"\.?", line, re.IGNORECASE):
            actual = relation or m["r"].lower()
            if actual != slot.relation:
                if {actual, slot.relation} == {"permit", "prohibit"}:
                    return "CONTRADICTED", None
                return (
                    "ACTION_MISMATCH" if slot.kind == "person" else "RELATION_MISMATCH"
                ), None
            value = m["v"].removesuffix(".")
            return mismatch(slot, value), value
    return "SUBJECT_MISMATCH", None


def cite(chunk, page, start, end, a, b, value):
    if not (
        page
        and page.sha256 == chunk.sha256
        and page.source == chunk.source
        and page.page == chunk.page
        and 0 <= chunk.start <= start <= a < b <= end <= chunk.end <= len(page.text)
        and page.text[chunk.start : chunk.end] == chunk.text
        and page.text[a:b] == value
    ):
        return None
    return {
        "source": page.source,
        "page": page.page,
        "sha256": page.sha256,
        "start": start,
        "end": end,
        "text": page.text[start:end],
        "value": value,
        "value_start": a,
        "value_end": b,
        "chunk": chunk.id,
    }


def proofs(slot, chunk, page, cells, context):
    if (
        not page
        or page.sha256 != chunk.sha256
        or page.text[chunk.start : chunk.end] != chunk.text
    ):
        yield "MISSING_CITATION", None
        return
    if page.method == "ocr":
        yield "MISSING_CITATION", None
        return
    under_heading = False
    for match in re.finditer(r"(?m)^[^\n]+", page.text):
        if re.match(r"^(?:#{1,6}|\d+\.?|revision|section|version)\s+", match[0], re.I):
            under_heading = True
        if match.start() < chunk.start or match.end() > chunk.end or "|" in match[0]:
            continue
        if under_heading:
            yield "SCOPE_MISMATCH", None
            continue
        reason, value = bind(slot, match[0].strip(), context)
        if reason:
            yield reason, None
            continue
        offset = match.start() + (
            match[0].index(value) if slot.kind == "person" else match[0].rindex(value)
        )
        evidence = cite(
            chunk, page, match.start(), match.end(), offset, offset + len(value), value
        )
        yield (None if evidence else "MISSING_CITATION"), evidence
    if not context:
        return
    for cell in cells:
        if (cell.source, cell.page) != (
            chunk.source,
            chunk.page,
        ) or cell.subject.lower() != slot.subject:
            continue
        if (
            cell.section
            or slot.scope
            or cell.caption
            or getattr(cell, "column_path", ())
        ):
            yield "SCOPE_MISMATCH", None
            continue
        row = cell.original.split("|")
        header = cell.header.split("|")
        n = cell.column
        if not (
            0 < n < len(row) == len(header)
            and header[n].strip().lower() == slot.relation
            and row[0].strip().lower() == slot.subject
            and row[n].strip() == cell.value
            and sum(x.strip().lower() == slot.relation for x in header) == 1
        ):
            continue
        if (
            cell.sha256 != page.sha256
            or cell.header_start < chunk.start
            or page.text[cell.header_start : cell.header_start + len(cell.header)]
            != cell.header
            or page.text[cell.start : cell.end] != cell.original
        ):
            yield "MISSING_CITATION", None
            continue
        if reason := mismatch(slot, cell.value):
            yield reason, None
            continue
        a = cell.start + sum(len(x) + 1 for x in row[:n]) + row[n].index(cell.value)
        ev = cite(
            chunk, page, cell.header_start, cell.end, a, a + len(cell.value), cell.value
        )
        yield (None if ev else "MISSING_CITATION"), ev
