import re

import requests

from rag.generation import ABSTAIN, extractive_answer, ollama_answer, valid_citation_ids
from rag.v2.store import RichHit


def checked(answer, texts):
    """Reject unknown citations and numbers absent from the cited text.
    This does not prove that a claim is entailed."""
    if answer.strip() == ABSTAIN:
        return True
    if not valid_citation_ids(answer, len(texts)):
        return False
    cited = ' '.join(texts[int(n) - 1] for n in re.findall(r'\[S(\d+)\]', answer))
    numbers = re.findall(r'\d+(?:\.\d+)?', re.sub(r'\[S\d+\]', '', answer))
    return set(numbers) <= set(re.findall(r'\d+(?:\.\d+)?', cited))


def answer(question, chunks, verdict, model=None):
    if not verdict.supported:
        return ABSTAIN, 'abstain'
    chosen = [RichHit(c, 0.) for c in chunks if c.id in verdict.evidence_ids]
    if model:
        try:
            text = ollama_answer(question, chosen, model)
            if checked(text, [h.chunk.text for h in chosen]):
                return text, 'ollama'
        except (requests.RequestException, ValueError):
            pass
    return extractive_answer(chosen), 'extractive'
