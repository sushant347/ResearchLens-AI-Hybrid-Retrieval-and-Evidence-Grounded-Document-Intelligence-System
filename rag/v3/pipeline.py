"""Week 3 adapters around the original document corpus and embedding cache."""

from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import numpy as np

from app_v2 import ARTIFACTS as WEEK2_ARTIFACTS, prepare_index
from rag.v2.chunks import token_windows
from rag.v2.store import PersistentIndex, fingerprint, storage_path
from .layout import TABLE_FIXTURE, apply_columns, table_view


ARTIFACTS = Path('artifacts/week03')
PROFILES = ('control', 'columns', 'tables', 'repaired')


@dataclass(frozen=True)
class Prepared:
    index: PersistentIndex
    cached: bool
    seconds: float
    layout_evidence: dict | None
    table_evidence: dict | None


def prepare(data, corpus, embedder, *, profile='control', artifacts=ARTIFACTS,
            ocr=True, lang='eng', dpi=200, strategy='token', size=220, overlap=32,
            semantic_threshold=0.45, use_cache=True):
    if profile not in PROFILES:
        raise ValueError(f'Unknown corpus profile: {profile}')
    start = perf_counter()
    artifacts = Path(artifacts)
    layout_evidence = None
    if profile in {'columns', 'repaired'}:
        corpus, layout_evidence = apply_columns(data, corpus)
    base_artifacts = artifacts if layout_evidence else WEEK2_ARTIFACTS
    base = prepare_index(corpus, embedder, strategy=strategy, size=size, overlap=overlap,
                         semantic_threshold=semantic_threshold, ocr=ocr, lang=lang,
                         dpi=dpi, artifacts=base_artifacts, use_cache=use_cache)
    if any(chunk.token_count > base.index.config['budget'] for chunk in base.index.chunks):
        raise ValueError('The controlled index contains an oversized chunk')
    if profile in {'tables', 'repaired'}:
        view, spans = table_view(data, corpus[0])
        if spans:
            tokenizer = embedder.model.tokenizer
            budget = base.index.config['budget']
            chunks = []
            locations = {}
            for span in spans:
                strategy = f'table-{span.table}-row-{span.row}'
                additions = token_windows(view, tokenizer, budget, min(32, budget - 1),
                                          span.start, span.end, strategy)
                chunks.extend(additions)
                for chunk in additions:
                    locations[chunk.id] = {'table': span.table, 'row': span.row}
            table_evidence = {'source': TABLE_FIXTURE, 'page': view.page,
                              'rows': [chunk.text for chunk in chunks]}
            index, cached = _augment(base.index, chunks, locations, embedder, artifacts, use_cache)
            return Prepared(index, base.cached and cached, perf_counter() - start,
                            layout_evidence, table_evidence)
    return Prepared(base.index, base.cached, perf_counter() - start, layout_evidence, None)


def _augment(base, chunks, locations, embedder, artifacts, use_cache):
    config = dict(base.config, table_rows=locations)
    target = storage_path(artifacts / 'indexes' / fingerprint(config))
    if use_cache and target.exists():
        try:
            return PersistentIndex.load(target, embedder, config), True
        except (OSError, ValueError):
            try:
                target.rename(target.with_name(f'.invalid-{uuid4().hex}'))
            except FileNotFoundError:
                pass
    vectors = embedder.encode([chunk.text for chunk in chunks])
    index = PersistentIndex((*base.chunks, *chunks), np.concatenate((base.matrix, vectors)),
                            embedder, config)
    if use_cache:
        try:
            index.save(target)
        except FileExistsError:
            return PersistentIndex.load(target, embedder, config), True
    return index, False
