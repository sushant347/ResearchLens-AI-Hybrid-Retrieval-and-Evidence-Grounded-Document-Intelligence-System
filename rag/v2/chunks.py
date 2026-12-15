"""Window or segment cleaned page text without losing source offsets."""

from dataclasses import dataclass
import hashlib
import json
import re

import numpy as np

from .documents import DocumentPage


SENTENCE_PATTERN = re.compile(r'[^.!?\n]+(?:[.!?]+|(?=\n|$))|[.!?]+')


@dataclass(frozen=True)
class RichChunk:
    id: str
    source: str
    page: int
    text: str
    sha256: str
    kind: str
    method: str
    page_kind: str
    start: int
    end: int
    strategy: str
    token_count: int


def count_tokens(tokenizer, text: str) -> int:
    return len(tokenizer(text, add_special_tokens=False, truncation=False,
                         verbose=False)['input_ids'])


def _check_window(size: int, overlap: int):
    if size <= 0 or not 0 <= overlap < size:
        raise ValueError('Require size > 0 and 0 <= overlap < size')


def _make_chunk(page: DocumentPage, start, end, strategy, token_count) -> RichChunk:
    text = page.text[start:end]
    key = json.dumps([page.source, page.sha256, page.page, start, end, strategy, text],
                     ensure_ascii=False)
    cid = hashlib.sha256(key.encode('utf-8')).hexdigest()
    return RichChunk(cid, page.source, page.page, text, page.sha256, page.kind,
                     page.method, page.page_kind, start, end, strategy, token_count)


def token_windows(page, tokenizer, size=160, overlap=24, begin=0, finish=None,
                  strategy='token'):
    _check_window(size, overlap)
    spans = tokenizer(page.text[begin:finish], add_special_tokens=False,
                      return_offsets_mapping=True, truncation=False, verbose=False)['offset_mapping']
    chunks = []
    left = 0
    while left < len(spans):
        right = min(left + size, len(spans))
        start = begin + spans[left][0]
        while True:
            end = begin + spans[right - 1][1]
            count = count_tokens(tokenizer, page.text[start:end])
            if count <= size:
                break
            right -= 1
            if right <= left:
                raise ValueError(f'A token span exceeds the {size}-token budget in {page.source}')
        chunk = _make_chunk(page, start, end, strategy, count)
        if count and (not chunks or chunks[-1].id != chunk.id):
            chunks.append(chunk)
        if right == len(spans):
            break
        # Start from the actual end after re-tokenization. A fixed stride could leave gaps.
        left = max(left + 1, right - overlap)
    return chunks


def word_windows(page, tokenizer, size=180, overlap=30):
    _check_window(size, overlap)
    spans = list(re.finditer(r'\S+', page.text))
    chunks = []
    for left in range(0, len(spans), size - overlap):
        right = min(left + size, len(spans))
        start, end = spans[left].start(), spans[right - 1].end()
        count = count_tokens(tokenizer, page.text[start:end])
        if count:
            chunks.append(_make_chunk(page, start, end, 'word', count))
        if right == len(spans):
            break
    return chunks


def semantic_chunks(page, tokenizer, embedder, size=160, min_tokens=40, threshold=0.45,
                    overlap=None):
    if not 0 < min_tokens <= size or not 0 <= threshold <= 2:
        raise ValueError('Invalid semantic chunking parameters')
    overlap = min(24, size - 1) if overlap is None else overlap
    _check_window(size, overlap)
    spans = [(match.end() - len(match.group().lstrip()), match.end())
             for match in SENTENCE_PATTERN.finditer(page.text) if match.group().strip()]
    if not spans:
        return []
    if len(spans) > 1:
        vectors = embedder.encode([page.text[a:b] for a, b in spans])
        distances = 1 - np.clip(np.sum(vectors[:-1] * vectors[1:], axis=1), -1, 1)
    else:
        distances = ()
    chunks = []

    def emit(start, end, count):
        if count > size:
            chunks.extend(token_windows(page, tokenizer, size, overlap, start, end, 'semantic'))
        elif count:
            chunks.append(_make_chunk(page, start, end, 'semantic', count))

    start, end = spans[0]
    count = count_tokens(tokenizer, page.text[start:end])
    for distance, (next_start, next_end) in zip(distances, spans[1:]):
        proposed = count_tokens(tokenizer, page.text[start:next_end])
        if proposed > size or (count >= min_tokens and distance > threshold):
            emit(start, end, count)
            start = next_start
            count = count_tokens(tokenizer, page.text[start:next_end])
        else:
            count = proposed
        end = next_end
    emit(start, end, count)
    return chunks
