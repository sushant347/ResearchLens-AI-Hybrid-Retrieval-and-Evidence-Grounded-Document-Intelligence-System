"""Conservative sentence-level support with explicit answer-type and content checks."""
from dataclasses import dataclass
import math
import re

from rag.v3.sparse import tokenize


STOP = set('a an the is are was were be been do does did of in on at to for from by with and or '
           'what which who whom when where how many much long often it its this that there any '
           'can could will would per as s used use get gets actual exactly about please'.split())
ALIASES = {
    'capacity': ('hold', 'holds', 'holding', 'accommodate', 'accommodates', 'seat', 'seats', 'sit', 'fit', 'fits', 'capacity'),
    'person': ('visitor', 'visitors', 'people', 'persons', 'customer', 'customers', 'passenger', 'passengers'),
    'cost': ('cost', 'costs', 'price', 'priced', 'fee', 'fees', 'charge', 'charges'),
    'weight': ('weight', 'weigh', 'weighs', 'heavy', 'weighed'),
    'manage': ('manage', 'manages', 'managed', 'management', 'supervise', 'supervises'),
    'lead': ('lead', 'leads', 'led', 'heads'),
    'calibrate': ('calibrate', 'calibrates', 'calibrated', 'calibration'),
    'install': ('install', 'installs', 'installed', 'installation'),
    'repair': ('repair', 'repairs', 'repaired', 'repairing', 'fix', 'fixed'),
    'operate': ('run', 'runs', 'running', 'operate', 'operates', 'operating'),
    'open': ('open', 'opens', 'opening', 'opened'),
    'close': ('close', 'closes', 'closing', 'closed'),
    'grow': ('grow', 'grows', 'growing', 'grown', 'cultivate', 'cultivates'),
    'store': ('store', 'stores', 'stored', 'contain', 'contains', 'containment'),
    'have': ('have', 'has', 'had'),
    'test': ('test', 'tests', 'tested', 'testing'),
    'minute': ('minute', 'minutes', 'min', 'mins'),
    'hour': ('hour', 'hours', 'hr', 'hrs'),
    'kilogram': ('kilogram', 'kilograms', 'kg', 'kgs'),
    'gram': ('gram', 'grams', 'g'),
    'rupee': ('rupee', 'rupees', 'npr', 'rs'),
    'dollar': ('dollar', 'dollars', 'usd'),
    'weekday': ('weekday', 'weekdays'),
}
CANONICAL = {alias: key for key, aliases in ALIASES.items() for alias in aliases}
RELATIONS = {'capacity', 'cost', 'weight', 'manage', 'lead', 'calibrate', 'install', 'repair',
             'operate', 'open', 'close', 'grow', 'store', 'test'}
MONTH = r'(January|February|March|April|May|June|July|August|September|October|November|December)'
DATE = rf'\b(?:19|20)\d\d\b|\b{MONTH}\b|\b(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b'
NUMBER = r'(?<![\w-])[-+]?\d+(?:\.\d+)?(?![\w-])'
NEGATION = re.compile(r"\b(?:not|never|no|cannot|without)\b|n't\b", re.I)
PERSON = re.compile(r'\b(?:Dr\.\s+)?[A-Z][a-z]+\s+[A-Z][a-z]+\b')
YES_NO = re.compile(r'^(is|are|does|do|did|can|has|was|will)\b', re.I)
MARKERS = (
    (r'\b(price|cost|fee|salary|charge)\b', r'(\$|€|£|\bRs\.?|\bNPR\b|\bUSD\b|rupees|dollars)'),
    (r'\btemperature\b', r'-?\d+(?:\.\d+)?\s*(?:°|degrees|celsius|fahrenheit)'),
    (r'\b(weight|weigh|heavy)\b', r'\d+(?:\.\d+)?\s*(?:kg|kilograms?|grams?|tonnes?|pounds?)\b'),
    (r'\b(what time|timestamp)\b', r'\b\d{1,2}:\d\d\b'),
    (r'^when\b|\b(date|year)\b', DATE),
    (r'\bhow long\b', r'\b\d+(?:\.\d+)?\s*(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)\b'),
    (r'\bhow often\b', r'\b(?:every|twice|once|daily|weekly|monthly|yearly)\b'),
    (r'\bhow (many|much)\b|\bcapacity\b', NUMBER),
)


@dataclass(frozen=True)
class Verdict:
    supported: bool
    reason: str
    score: float
    evidence_ids: tuple = ()
    spans: tuple = ()
    span_ids: tuple = ()
    yes_no: str | None = None


def stem(word):
    if word in CANONICAL:
        return CANONICAL[word]
    if word.endswith('ies') and len(word) > 4:
        return word[:-3] + 'y'
    if word.endswith('s') and not word.endswith('ss') and len(word) > 3:
        return word[:-1]
    return word


def terms(text):
    text = text.replace('’', "'").replace("'s", '')
    return {stem(token) for token in tokenize(text) if token not in STOP}


def sentences(text):
    return [sentence.strip() for sentence in re.split(
        r'(?<!Dr\.)(?<!Mr\.)(?<!Ms\.)(?<=[.!?])\s+|\n+', text) if sentence.strip()]


def parts(question):
    return [part.strip() for part in re.split(
        r',?\s+and\s+(?=(?:what|who|when|where|how|which)\b)', question, flags=re.I)
            if part.strip()]


def anchors(question):
    words = re.findall(r'[\w-]+', question)
    return {stem(word.casefold()) for i, word in enumerate(words)
            if (i > 0 and word[0].isupper() and word.casefold() not in STOP)
            or (any(ch.isdigit() for ch in word) and not word.isdigit())}


def _has_person(sentence):
    return any(match.group().split()[0] not in {'The', 'A', 'An', 'This', 'Its'}
               for match in PERSON.finditer(sentence))


def _context_terms(sentence, preceding):
    current = terms(sentence)
    if preceding and re.match(r'^(?:it|its|they|their)\b', sentence, re.I):
        subject = re.split(r'\b(?:is|are|has|have|holds?|seats?|grows?|opens?|closes?|costs?|runs?)\b',
                           preceding, maxsplit=1, flags=re.I)[0]
        current |= terms(subject)
    return current


def _quantity(question, sentence):
    values = re.findall(NUMBER, question)
    actual = re.findall(NUMBER, sentence)
    if not values:
        return 'No' if bool(NEGATION.search(question)) != bool(NEGATION.search(sentence)) else 'Yes'
    if len(set(values)) != 1 or len(set(actual)) != 1:
        return None
    requested = re.search(NUMBER + r'\s+([\w-]+)', question)
    observed = re.search(NUMBER + r'\s+([\w-]+)', sentence)
    if requested and (not observed or stem(requested[1].casefold()) != stem(observed[1].casefold())):
        return None
    equal = values[0] == actual[0]
    if NEGATION.search(question):
        equal = not equal
    if NEGATION.search(sentence):
        equal = not equal
    return 'Yes' if equal else 'No'


def _same_proposition(question, sentence):
    def words(text):
        return [stem(word) for word in tokenize(text)
                if word not in STOP and word not in {'no', 'not', 'never'}
                and not re.fullmatch(NUMBER, word)]

    requested, observed = words(question), words(sentence)
    return bool(requested) and any(observed[i:i + len(requested)] == requested
                                   for i in range(len(observed) - len(requested) + 1))


def _count_unit(part, sentence):
    target = re.match(r'^how many\s+(.+?)(?:\s+(?:do|does|did|is|are|can|will|were|was)\b|\?)',
                      part, re.I)
    if not target:
        return True
    expected = [stem(word) for word in tokenize(target[1]) if word not in STOP]
    return any([stem(word) for word in tokenize(sentence[m.end():])][:len(expected)] == expected
               for m in re.finditer(NUMBER, sentence))


def verify(question, hits, threshold=.8):
    if not math.isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError('Evidence threshold must be between zero and one')
    if not hits:
        return Verdict(False, 'no_candidates', 0.)
    pieces = parts(question)
    scores, ids, spans = [], [], []
    yes_no_answer = None
    for part in pieces:
        yes_no = bool(YES_NO.match(part))
        wanted = terms(part)
        if yes_no:
            wanted = {term for term in wanted if not re.fullmatch(NUMBER, term)
                      and term not in {'not', 'no', 'never'}}
        names = anchors(part)
        relations = wanted & RELATIONS
        pattern = next((p for q, p in MARKERS if re.search(q, part, re.I)), None)
        asks_person = bool(re.match(r'^who\b', part, re.I))
        # A typed value can establish the requested attribute without repeating its name.
        if pattern:
            wanted -= {'time', 'temperature', 'date', 'year'}
        candidates = []
        saw_missing_type = False
        saw_entity = not names
        for cid, text in hits:
            previous = None
            for sentence in sentences(text):
                here = _context_terms(sentence, previous)
                span = (previous + ' ' + sentence
                        if previous and not wanted <= terms(sentence) and wanted <= here
                        else sentence)
                previous = sentence
                if not names <= here:
                    continue
                saw_entity = True
                if not relations <= here or not wanted or not wanted & here:
                    continue
                if (pattern and not re.search(pattern, sentence, re.I)
                        or asks_person and not _has_person(sentence)):
                    saw_missing_type = True
                    continue
                # Every remaining content slot must occur in the relevant span.
                if not wanted <= here:
                    continue
                if not _count_unit(part, sentence):
                    continue
                polarity = _quantity(part, sentence) if yes_no and _same_proposition(part, sentence) else None
                if yes_no and polarity is None:
                    continue
                if not yes_no and NEGATION.search(sentence) and not NEGATION.search(part):
                    continue
                candidates.append((1., cid, span, polarity))
        candidates.sort(key=lambda row: (-row[0], str(row[1]), row[2]))
        if not candidates:
            reason = 'missing_part' if len(pieces) > 1 else (
                'missing_entity' if not saw_entity else
                'missing_attribute' if saw_missing_type or pattern and not asks_person else 'below_threshold')
            return Verdict(False, reason, 0.)
        top = candidates[0]
        if (pattern or yes_no) and len({tuple(re.findall(NUMBER, row[2])) for row in candidates}) > 1:
            return Verdict(False, 'conflicting_evidence', top[0])
        if asks_person and len({tuple(PERSON.findall(row[2])) for row in candidates}) > 1:
            return Verdict(False, 'conflicting_evidence', top[0])
        scores.append(top[0])
        ids.append(top[1])
        spans.append(top[2])
        if yes_no:
            yes_no_answer = top[3]
    if not scores or min(scores) < threshold:
        return Verdict(False, 'below_threshold', min(scores, default=0.))
    return Verdict(True, 'supported', min(scores), tuple(dict.fromkeys(ids)),
                   tuple(spans), tuple(ids), yes_no_answer)
