"""Rule-based evidence sufficiency. Relevance scores are never treated as support."""
from dataclasses import dataclass
import math
import re

from rag.v3.sparse import tokenize

STOP = set('a an the is are was were be been do does did of in on at to for from by with and or '
           'what which who whom when where how many much long often it its this that there any '
           'has have had can could will would per as s used use get gets'.split())
MONTH = r'(January|February|March|April|May|June|July|August|September|October|November|December)'
NEEDS = (  # (question pattern, pattern the evidence sentence must contain)
    (r'\b(price|cost|fee|salary)\b', r'(\$|€|£|\bRs\.?|\bNPR\b|\bUSD\b|rupees|dollars)'),
    (r'\btemperature\b', r'-?\d+(\.\d+)?\s*(°|degrees|celsius|fahrenheit)'),
    (r'\b(weight|heavy)\b', r'\d+(\.\d+)?\s*(kg|kilograms?|grams?|tonnes?|pounds?)\b'),
    (r'^when\b|\b(date|year)\b', rf'\b(19|20)\d\d\b|{MONTH}|\b(Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day'),
    (r'\bwhat time\b|\btimestamp\b', r'\b\d{1,2}:\d\d\b'),
    (r'\bhow (many|much|long|often)\b|\bcapacity\b',
     r'\d|\b(one|two|three|four|five|six|seven|eight|nine|ten|daily|weekly|monthly|yearly)\b'),
)


@dataclass(frozen=True)
class Verdict:
    supported: bool
    reason: str
    score: float
    evidence_ids: tuple = ()
    spans: tuple = ()


def stem(word):
    for suffix in ('ing', 'ed', 'es', 's', 'e'):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[:-len(suffix)]
    return word


def terms(text):
    return {stem(t) for t in tokenize(text.replace('’', "'").replace("'s", '')) if t not in STOP}


def parts(question):
    split = re.split(r',?\s+and\s+(?=(?:what|who|when|where|how|which)\b)', question, flags=re.I)
    return [p.strip() for p in split if p.strip()]


def anchors(question):
    """Names, identifiers and numbers that must appear in the supporting chunk."""
    words = re.findall(r'[\w-]+', question)
    return {stem(w.casefold()) for i, w in enumerate(words)
            if (i and w[0].isupper()) or any(c.isdigit() for c in w)} - STOP


def best_span(part, names, hits):
    wanted = terms(part)
    pattern = next((p for q, p in NEEDS if re.search(q, part, re.I)), None)
    found, lacked_attribute = [], False
    yes_no = re.match(r'(is|are|does|do|did|can|has|was)\b', part, re.I)
    for cid, text in hits:
        context = terms(text)
        # A yes/no question may be answered by a different value ("42", not "100").
        required = {n for n in names if not (yes_no and n.isdigit())}
        if not required <= context:
            continue
        for sentence in re.split(r'(?<=[.!?])\s+|\n+', text):
            here = terms(sentence)
            if not wanted or not wanted & here:
                continue
            # Names may come from the surrounding chunk; other terms must be in the sentence.
            score = len(wanted & (here | (names & context))) / len(wanted)
            if pattern and not re.search(pattern, sentence, re.I):
                lacked_attribute = True
                continue
            found.append((score, cid, sentence.strip()))
    found.sort(key=lambda row: (-row[0], str(row[1]), row[2]))
    return found, lacked_attribute, pattern


def verify(question, hits, threshold=.75):
    """hits: (evidence_id, text) pairs, already ranked."""
    if not hits:
        return Verdict(False, 'no_candidates', 0.)
    names, scores, ids, spans = anchors(question), [], [], []
    pieces = parts(question)
    for part in pieces:
        found, lacked, pattern = best_span(part, names & terms(part) or names, hits)
        score = found[0][0] if found else 0.
        scores.append(score)
        if not found or score < threshold:
            reason = ('missing_part' if len(pieces) > 1 else
                      'missing_attribute' if lacked else 'below_threshold')
            return Verdict(False, reason, min(scores))
        ties = {s for sc, _, s in found if sc == score}
        if pattern and len({tuple(re.findall(r'\d+(?:\.\d+)?', s)) for s in ties}) > 1:
            return Verdict(False, 'conflicting_evidence', score)
        ids.append(found[0][1])
        spans.append(found[0][2])
    return Verdict(True, 'supported', min(scores), tuple(dict.fromkeys(ids)), tuple(spans))
