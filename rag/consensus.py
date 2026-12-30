"""Opt-in answer recovery by two extractive readers on the same source span."""

import re
from time import perf_counter

from rag.v4.evidence import NEGATION, YES_NO, parts
from rag.v5.answerability import Answerability
from rag.v6.links import reject, slots

MODEL = "deepset/roberta-base-squad2"
REVISION = "adc3b06f79f797d1c575d5479d6f5efe54a9e3b4"
CONDITION = re.compile(
    r"\b(?:unless|except|excluding|only if|only when|provided that)\b", re.I
)
CURRENCY = re.compile(r"[$€£]|\b(?:USD|NPR|Rs|dollars?|rupees?)\b", re.I)


class SecondReader(Answerability):
    def __init__(self):
        start = perf_counter()
        import torch
        from transformers import AutoModelForQuestionAnswering, AutoTokenizer

        self.torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=REVISION)
        self.model = (
            AutoModelForQuestionAnswering.from_pretrained(
                MODEL, revision=REVISION, use_safetensors=True
            )
            .cpu()
            .eval()
        )
        self.load_seconds = perf_counter() - start


def eligible(question, verdict):
    queries, comparison = slots(question)
    return (
        verdict["reason"] == "no_bound_span"
        and not verdict["accepted"]
        and not comparison
        and len(queries) == len(parts(question)) <= 2
        and not any(YES_NO.match(q) or NEGATION.search(q) for q in queries)
        and not re.search(
            r"\b(?:table|figure|versus|compare|two|both|respectively)\b", question, re.I
        )
    )


def compatible(query, answer, excerpt, source):
    if (
        not answer
        or "|" in excerpt
        or CONDITION.search(excerpt)
        or NEGATION.search(excerpt)
    ):
        return False
    # Require explicit document references and product IDs to survive retrieval.
    for ref in re.findall(r"\b[A-Z]{2,}\s+\d+(?:-\d+)?\b", query):
        if ref.lower().replace(" ", "-") + ".pdf" != source.lower():
            return False
    for ident in re.findall(r"\b[A-Za-z]+\d*-\d+(?:/\d+)?\b", query):
        if not re.search(
            r"(?<![\w-])" + re.escape(ident) + r"(?![\w/-])", excerpt, re.I
        ):
            return False
    for name in (
        re.findall(r"\b[A-Z][a-z]{2,}\b", query)[1:] if query[:1].isupper() else ()
    ):
        if name not in excerpt and name.lower() not in source.lower():
            return False
    if re.search(r"\b(?:price|cost|fee|pay|salary)\b", query, re.I):
        return bool(CURRENCY.search(answer) and re.search(r"\d", answer))
    person = re.match(r"^(?:who|which person)\s+(\w+)", query, re.I)
    if person:
        # Two models can agree on a person associated with a different action.
        action = person[1].casefold()
        if action in {"is", "are", "was", "were", "did", "does", "has", "had"}:
            return False
        if not re.search(r"\b" + re.escape(action) + r"\b", excerpt, re.I):
            return False
        return bool(
            re.fullmatch(r"(?:Dr\. )?[A-Z][\w'-]+(?: [A-Z][\w'-]+){1,3}", answer)
        )
    if re.match("(?i)^how often", query):
        return bool(
            re.search(
                r"\b(?:every|daily|weekly|monthly|yearly|once|twice)\b", answer, re.I
            )
        )
    if re.search(r"\b(?:weigh|heavy|weight)\b", query, re.I):
        return bool(
            re.fullmatch(
                r"[+-]?\d+(?:\.\d+)?\s*(?:kg|g|pounds?|kilograms?)", answer, re.I
            )
        )
    if re.match(r"^how long", query, re.I):
        return bool(
            re.search(
                r"\b(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)\b",
                answer,
                re.I,
            )
        )
    return True


def bound_span(query, chunk, proposal, witnesses):
    a, b = proposal["start"], proposal["end"]
    if not (0 <= a < b <= len(chunk.text) and chunk.text[a:b] == proposal["text"]):
        return None
    if not any(
        p["chunk"] == chunk.id
        and min(b, p["end"]) - max(a, p["start"])
        >= 0.6 * min(b - a, p["end"] - p["start"])
        and p["end"] > p["start"]
        and chunk.text[p["start"] : p["end"]] == p["text"]
        for p in witnesses
    ):
        return None
    if a and chunk.text[a - 1] in "+-−" and chunk.text[a].isdigit():
        a -= 1
    value = chunk.text[a:b].strip()
    # Preserve source punctuation and line wraps around the extracted value.
    boundaries = [
        m.end() for m in re.finditer(r"(?<!Dr\.)(?<=[.!?])\s+|\n\n+", chunk.text)
    ]
    start = max((i for i in boundaries if i <= a), default=0)
    end = next((i for i in boundaries if i >= b), len(chunk.text))
    excerpt = chunk.text[start:end]
    if len(excerpt) > 900 or not compatible(query, value, excerpt, chunk.source):
        return None
    offset = chunk.start
    return dict(
        source=chunk.source,
        page=chunk.page,
        sha256=chunk.sha256,
        chunk=chunk.id,
        text=excerpt,
        start=offset + start,
        end=offset + end,
        slot=query,
        id=f"{chunk.source}:p{chunk.page}:{offset + start}-{offset + end}",
        value=value,
        value_start=offset + a,
        value_end=offset + b,
    )


def consensus(question, chunks, first, second, margin):
    if first["error"] or second["error"]:
        return reject("READER_UNAVAILABLE")
    if first["slots"] != parts(question) or second["slots"] != first["slots"]:
        return reject("MISSING_SLOT")
    lookup = {c.id: c for c in chunks}
    evidence = []
    for query, witnesses, proposals in zip(
        first["slots"], first["candidates"], second["candidates"], strict=True
    ):
        matches = []
        for p in proposals:
            if p["margin"] <= margin or p["chunk"] not in lookup:
                continue
            span = bound_span(query, lookup[p["chunk"]], p, witnesses)
            if span:
                matches.append(span)
        if not matches:
            return reject("NO_AGREEMENT")
        if len({s["value"].casefold() for s in matches}) > 1:
            return reject("CONFLICT")
        evidence.append(matches[0])
    return dict(
        accepted=True,
        reason="AGREED_SPANS",
        evidence=evidence,
        answer=" | ".join(s["value"] for s in evidence),
        derived=False,
    )
