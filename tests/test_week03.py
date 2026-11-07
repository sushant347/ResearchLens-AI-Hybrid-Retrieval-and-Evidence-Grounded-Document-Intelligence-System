from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pymupdf
import pytest
from qdrant_client import models

from evaluate_v3 import diagnose, exact_parity, metrics, split_questions, summarize
from rag.v2.chunks import RichChunk
from rag.v2.documents import load_corpus
from rag.v2.store import PersistentIndex
from rag.v3.dense import QdrantDense
from rag.v3.gate import EvidenceGate, checked_cutoff, choose_threshold, gate_settings
from rag.v3.hybrid import Result, Retriever, fuse
from rag.v3.layout import apply_columns, table_view, two_column_body
from rag.v3.sparse import BM25, tokenize


FIXTURES = Path(__file__).resolve().parents[1] / 'data' / 'week02'


def chunk(id, text, kind='txt', page=1):
    return RichChunk(id, f'{id}.{kind}', page, text, 'fixture', kind, 'text',
                     'physical' if kind == 'pdf' else 'logical',
                     0, len(text), 'token', len(text.split()))


class FakeEmbedder:
    def __init__(self):
        self.calls = []

    def encode(self, texts):
        self.calls.append(tuple(texts))
        return np.array([[1., 0.] if 'alpha' in text else [0., 1.] for text in texts],
                        dtype=np.float32)


def index_for(*chunks):
    return PersistentIndex.build(chunks, FakeEmbedder(), {'size': 220, 'corpus': 'fixture'})


@pytest.mark.parametrize(('text', 'expected'), [
    ('नेपाली 12.5 X-17', ['नेपाली', '12.5', 'x-17']),
    ('cafe\u0301 M_100... ', ['café', 'm_100']),
    ('-. / !!!', []),
])
def test_bm25_tokenization(text, expected):
    assert tokenize(text) == expected


def test_bm25_rare_identifier_and_disjoint_query():
    a = chunk('a', 'Rare Rainbird X-17 capacity 80 kg')
    b = chunk('b', 'Another logger capacity log')
    search = BM25([a, b])
    assert search.search('X-17 capacity')[0][0] == a
    assert search.search('completely-disjoint') == []


def test_bm25_ties_and_filters_before_ranking():
    a = chunk('a', 'rainbird', 'docx', 2)
    b = chunk('b', 'rainbird', 'pdf')
    search = BM25([b, a])
    assert [c.id for c, _ in search.search('rainbird')] == ['a', 'b']
    assert search.search('rainbird', 1, source='b.pdf', kind='pdf', page=1)[0][0] == b
    assert search.search('rainbird', 1, source='b.pdf', page=2) == []


def test_rrf_agreement_and_duplicate_branch_hits():
    a, b, c = (chunk(key, key) for key in 'abc')
    hits = fuse([(a, .9), (b, .8), (b, .7)], [(c, 20.), (b, 10.)])
    assert hits[0] == Result(b, pytest.approx(2 / 62), .8, 10., 2, 2)
    assert len(hits) == 3
    assert fuse([], []) == []


@pytest.mark.parametrize('kwargs', [{'constant': 0}, {'limit': -1}, {'weights': (1., float('nan'))}])
def test_rrf_rejects_invalid_settings(kwargs):
    with pytest.raises(ValueError):
        fuse([], [], **kwargs)


def test_sparse_and_numpy_do_not_require_qdrant():
    index = index_for(chunk('a', 'alpha details'), chunk('b', 'beta'))
    assert Retriever(index, mode='sparse').search('details')[0].chunk.id == 'a'
    assert Retriever(index, mode='numpy').search('alpha', 1)[0].chunk.id == 'a'
    with pytest.raises(ValueError):
        Retriever(index, mode='hybrid')
    with pytest.raises(ValueError):
        Retriever(index, mode='sparse').search('  ')


def test_gate_uses_only_the_cached_vectors_of_returned_chunks():
    index = index_for(chunk('a', 'alpha'), chunk('b', 'beta'))
    gate = EvidenceGate(index)
    assert gate.score('alpha', []) is None
    assert gate.score('alpha', [Result(index.chunks[1], 150.)]) == 0
    assert index.embedder.calls == [('alpha', 'beta'), ('alpha',)]


def test_threshold_and_calibration_compatibility():
    selected = choose_threshold([(.8, True), (.2, False), (None, False)], [.1, .5, .9])
    assert selected.cutoff == .5 and selected.balanced_accuracy == 1
    index = index_for(chunk('a', 'alpha'))
    config = gate_settings(index, Retriever(index, mode='numpy'), 3)
    assert checked_cutoff(dict(settings=config, cutoff=.5), config) == .5
    with pytest.raises(ValueError, match='does not match'):
        checked_cutoff(dict(settings=config, cutoff=.5), dict(config, k=4))
    with pytest.raises(ValueError, match='unsupported'):
        choose_threshold([(.8, True)])


def test_qdrant_exact_parity_including_top_k_ties_and_filters():
    index = index_for(chunk('b', 'alpha', 'docx'), chunk('a', 'alpha', 'pdf', 2),
                      chunk('c', 'beta', 'pdf', 2))
    with QdrantDense(index) as dense:
        for k in (1, 3, 10):
            parity = exact_parity(index, dense, [('alpha', {}), ('alpha', {'page': 2}),
                                                ('alpha', {'kind': 'docx', 'source': 'b.docx'}),
                                                ('alpha', {'kind': 'txt'})], k)
            assert parity['max_difference'] == pytest.approx(0)
        assert dense.search('alpha', 1)[0][0].id == 'b'
        assert Retriever(index, dense).search('alpha', 1, page=2)[0].chunk.id == 'a'


def test_qdrant_reload_repairs_incomplete_or_incorrect_collection(tmp_path):
    index = index_for(chunk('a', 'alpha'), chunk('b', 'beta'))
    path = tmp_path / 'db'
    with QdrantDense(index, path) as dense:
        name = dense.name
        points = list(dense.records)
        dense.client.delete(name, models.PointIdsList(points=[points[0]]), wait=True)
    with QdrantDense(index, path) as reloaded:
        assert reloaded.name == name and reloaded.search('alpha', 1)[0][0].id == 'a'
        reloaded.client.set_payload(name, {'page': 99}, points=[points[0]], wait=True)
    with QdrantDense(index, path) as repaired:
        assert repaired.search('alpha', 1, page=1)[0][0].id == 'a'
        assert repaired.search('alpha', 1, page=99) == []


def test_qdrant_fingerprint_tracks_payload_and_embedding_bytes():
    index = index_for(chunk('a', 'alpha'))
    with QdrantDense(index) as original:
        initial = original.name
    payload = SimpleNamespace(chunks=(replace(index.chunks[0], page=2),),
                              matrix=index.matrix, embedder=index.embedder)
    changed = SimpleNamespace(chunks=index.chunks, matrix=np.array([[0., 1.]], dtype=np.float32),
                              embedder=index.embedder)
    with QdrantDense(payload) as other, QdrantDense(changed) as vectors:
        assert len({initial, other.name, vectors.name}) == 3


def test_qdrant_rejects_duplicate_chunks_and_wrong_query_dimension():
    first = chunk('a', 'alpha')
    with pytest.raises(ValueError, match='unique chunks'):
        QdrantDense(SimpleNamespace(chunks=(first, first), matrix=np.ones((2, 1))))
    index = index_for(first)
    with QdrantDense(index) as dense:
        index.embedder.encode = lambda texts: np.ones((len(texts), 3))
        with pytest.raises(ValueError, match='dimension'):
            dense.search('alpha')


def test_pdf_column_repair_preserves_header_and_physical_page():
    corpus = load_corpus(FIXTURES)
    updated, evidence = apply_columns(FIXTURES, corpus)
    assert evidence['before'].index('West pier') < evidence['before'].index('April')
    page = next(p for p in updated[0] if p.source == 'layout-notebook.pdf' and p.page == 1)
    assert page.text.index('Harbor Field Notebook') < page.text.index('East pier')
    assert page.text.index('East pier') < page.text.index('April') < page.text.index('West pier')
    assert page.text.index('West pier') < page.text.index('June')
    assert page.method == 'native-columns' and page.page_kind == 'physical'


def test_pdf_ambiguous_gutter_falls_back_and_records_issue(tmp_path):
    file = tmp_path / 'layout-notebook.pdf'
    with pymupdf.open() as document:
        page = document.new_page(width=612, height=792)
        page.insert_text((40, 140), 'Left')
        page.insert_text((350, 140), 'Right')
        page.insert_text((280, 165), 'Text crossing the central gutter')
        with pytest.raises(ValueError, match='gutter'):
            two_column_body(page, 100, 190)
        document.save(file)
    corpus = load_corpus(tmp_path)
    updated, evidence = apply_columns(tmp_path, corpus)
    assert evidence is None and updated[0] == corpus[0]
    assert any('gutter' in issue['error'] for issue in updated[2])


def test_docx_table_rows_keep_phrase_header_and_offsets():
    pages, _, _ = load_corpus(FIXTURES)
    view, spans = table_view(FIXTURES, pages)
    first = spans[0]
    assert (first.table, first.row) == (1, 2)
    assert view.text[first.start:first.end] == (
        'Quartz shelf | 42 samples\nStorage shelf: Quartz shelf | Capacity: 42 samples')
    assert view.page == 1 and view.page_kind == 'logical' and view.method == 'docx-table'


def _cases():
    gold = [{'source': 'a.txt', 'page': 1, 'phrase': 'reference phrase'}]
    return [{'id': 'da', 'split': 'dev', 'question': 'open window', 'gold': gold},
            {'id': 'db', 'split': 'dev', 'question': 'unwrap umbrella', 'gold': []},
            {'id': 'ta', 'split': 'test', 'question': 'eat lunch', 'gold': gold},
            {'id': 'tb', 'split': 'test', 'question': 'jump slowly', 'gold': []}]


@pytest.mark.parametrize('leak', ['id', 'question'])
def test_evaluation_rejects_split_leakage(leak):
    cases = _cases()
    cases[2][leak] = cases[0][leak]
    with pytest.raises(ValueError, match='leakage'):
        split_questions(cases)


def test_multi_part_metrics_and_gate_counts():
    gold = [{'source': 'a.txt', 'page': 1, 'phrase': 'reference phrase'},
            {'source': 'a.txt', 'page': 1, 'phrase': 'missing phrase'}]
    counts = metrics([Result(chunk('a', 'reference phrase'), .9)], gold)
    assert counts == {'hit': 1, 'recall': .5, 'rr': 1., 'complete': 0}
    rows = [dict(id='a', answerable=True, score=.2, ms=1., gated_ms=2., **counts),
            dict(id='b', answerable=False, score=.8, ms=1., gated_ms=2.)]
    output = summarize(rows, .5)
    assert output['false_accept'] == output['false_reject'] == 1.
    assert output['accepted_hit'] is None


def test_candidate_failure_is_classified_at_actual_fusion_depth():
    a, b = chunk('a', 'near miss'), chunk('b', 'desired evidence')
    index = index_for(a, b)
    branch = SimpleNamespace(search=lambda query, depth, **filters: [(a, 1.), (b, .9)][:depth])
    case = dict(id='t', question='example',
                gold=[dict(source='b.txt', page=1, phrase='desired evidence')])
    output = diagnose(index, branch, branch, [case], [dict(score=.8, hits=[])], .5, 1)[0]
    assert output['gold'][0]['stage'] == 'candidate_ranking'
    assert output['dense'][1]['id'] == 'b'
