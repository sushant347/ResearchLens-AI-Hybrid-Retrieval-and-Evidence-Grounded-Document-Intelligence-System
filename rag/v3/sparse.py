"""An in-memory BM25 inverted index over versioned chunks."""

from collections import Counter, defaultdict
import math
import unicodedata


def tokenize(text: str) -> list[str]:
    text = unicodedata.normalize('NFC', text).casefold()
    tokens = []
    start = 0
    for i, char in enumerate(text):
        if char.isalnum() or char in '-_.' or unicodedata.category(char).startswith('M'):
            continue
        token = text[start:i].strip('-_.')
        if token:
            tokens.append(token)
        start = i + 1
    last = text[start:].strip('-_.')
    if last:
        tokens.append(last)
    return tokens


def eligible(chunk, source=None, kind=None, page=None):
    return ((source is None or chunk.source == source)
            and (kind is None or chunk.kind == kind)
            and (page is None or chunk.page == page))


class BM25:
    def __init__(self, chunks, k1=1.5, b=0.75):
        self.chunks = tuple(chunks)
        if not self.chunks or not math.isfinite(k1) or k1 <= 0 or not 0 <= b <= 1:
            raise ValueError('Invalid BM25 configuration')
        self.k1 = k1
        self.postings = defaultdict(dict)
        lengths = []
        for i, chunk in enumerate(self.chunks):
            counts = Counter(tokenize(chunk.text))
            lengths.append(counts.total())
            for term, count in counts.items():
                self.postings[term][i] = count
        average = sum(lengths) / len(lengths) or 1
        self.length_factors = [k1 * (1 - b + b * length / average) for length in lengths]
        self.idf = {term: math.log1p((len(lengths) - len(posting) + 0.5) / (len(posting) + 0.5))
                   for term, posting in self.postings.items()}

    def search(self, query, k=10, source=None, kind=None, page=None):
        if not query.strip() or k <= 0:
            raise ValueError('Require a question and positive result count')
        scores = defaultdict(float)
        for term in sorted(set(tokenize(query))):
            posting = self.postings.get(term)
            if not posting:
                continue
            numerator = self.idf[term] * (self.k1 + 1)
            for i, count in posting.items():
                if eligible(self.chunks[i], source, kind, page):
                    scores[i] += numerator * count / (count + self.length_factors[i])
        order = sorted(scores, key=lambda i: (-scores[i], self.chunks[i].id))[:k]
        return [(self.chunks[i], scores[i]) for i in order]
