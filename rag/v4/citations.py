"""Claim-level checks for optional generated text, with an extractive fallback."""
import re

import requests

from rag.generation import ABSTAIN, ollama_answer, valid_citation_ids
from rag.v2.store import RichHit
from rag.v3.sparse import tokenize
from .evidence import NEGATION, NUMBER, STOP, sentences, stem


def canonical_words(text):
    words = []
    for fragment in re.split(f'({NUMBER})', text.replace('’', "'").replace("'s", '')):
        if re.fullmatch(NUMBER, fragment):
            words.append(fragment.lstrip('+'))
        else:
            words.extend(stem(word) for word in tokenize(fragment) if word not in STOP)
    return words


def supports_claim(claim, evidence):
    words = canonical_words(claim)
    if not words:
        return False
    for sentence in sentences(evidence):
        if bool(NEGATION.search(claim)) != bool(NEGATION.search(sentence)):
            continue
        source = canonical_words(sentence)
        if any(source[i:i + len(words)] == words for i in range(len(source) - len(words) + 1)):
            return True
    return False


def checked(answer, texts):
    """Every sentence must cite a source containing an equivalent normalized span."""
    if answer.strip() == ABSTAIN:
        return True
    if not valid_citation_ids(answer, len(texts)):
        return False
    claims = sentences(answer)
    if not claims:
        return False
    for claim in claims:
        ids = [int(n) - 1 for n in re.findall(r'\[S(\d+)\]', claim)]
        factual = re.sub(r'\[S\d+\]', '', claim).strip(' .')
        if not ids or not factual or not all(supports_claim(factual, texts[i]) for i in ids):
            return False
    return True


def answer(question, chunks, verdict, model=None):
    if not verdict.supported:
        return ABSTAIN, 'abstain'
    chosen = [RichHit(c, 0.) for c in chunks if c.id in verdict.evidence_ids]
    if not chosen:
        return ABSTAIN, 'abstain'
    if model and not verdict.yes_no:
        try:
            text = ollama_answer(question, chosen, model)
            if checked(text, [h.chunk.text for h in chosen]):
                return text, 'ollama'
        except (requests.RequestException, ValueError, RuntimeError):
            pass
    citation = {h.chunk.id: n for n, h in enumerate(chosen, 1)}
    excerpts = [f'[S{citation[cid]}] {span}' for cid, span in zip(verdict.span_ids, verdict.spans)
                if cid in citation]
    if not excerpts:
        return ABSTAIN, 'abstain'
    if verdict.yes_no:
        excerpts.insert(0, f'{verdict.yes_no}.')
    return '\n\n'.join(excerpts), 'extractive'
