import pytest

from rag.v3.sparse import BM25
from rag.v2.chunks import RichChunk
from rag.v4.calibration import choose_threshold
from rag.v4.citations import answer, checked
from rag.v4.contracts import Config
from rag.v4.evidence import verify
from rag.v4.fusion import weighted_rrf
from rag.v4.pipeline import Pipeline
from rag.v4.query_analysis import route
from rag.v4.reranker import PairReranker

QUARTZ = 'The Quartz shelf holds 42 samples.'


def chunk(i, text, source='a.txt'):
    return RichChunk(i, source, 1, text, 'x', 'txt', 'native', 'logical', 0, len(text), 'token', 5)


class Fake:
    def __init__(self, scores): self.scores = scores
    def predict(self, pairs, **_): return self.scores


def test_rrf_arithmetic():
    scores = dict(weighted_rrf(['d'], ['a', 'b', 'c', 'e', 'd'], sparse_weight=.7))
    assert scores['d'] == pytest.approx(.7 / 11 + .3 / 15)


def test_rrf_zero_weight_duplicates_ties_empty():
    assert [i for i, _ in weighted_rrf(['a', 'a'], ['z'], sparse_weight=1)] == ['a']
    assert [i for i, _ in weighted_rrf(['b'], ['a'])] == ['a', 'b']
    assert weighted_rrf([], []) == []


@pytest.mark.parametrize('kwargs', [{'sparse_weight': 2}, {'c': 0}])
def test_rrf_invalid(kwargs):
    with pytest.raises(ValueError):
        weighted_rrf([], [], **kwargs)


def test_reranker_order_and_empty():
    assert PairReranker(Fake([1, 3])).rank('q', [('a', 'x'), ('b', 'y')])[0][0] == 'b'
    assert PairReranker(Fake([])).rank('q', []) == []


@pytest.mark.parametrize('scores', [[1], [1, float('nan')]])
def test_reranker_bad_output(scores):
    with pytest.raises(ValueError):
        PairReranker(Fake(scores)).rank('q', [('a', 'x'), ('b', 'y')])


@pytest.mark.parametrize('question,supported', [
    ('How many samples does the Quartz shelf hold?', True),
    ('Does the Quartz shelf hold 100 samples?', True),
    ('What is the price of the Quartz shelf?', False),
    ('What is the weight of the Quartz shelf?', False),
    ('How many samples does the Onyx shelf hold?', False),
    ('How many samples does the Quartz shelf hold and who built it?', False),
])
def test_gate(question, supported):
    assert verify(question, [('a', QUARTZ)], .8).supported is supported


def test_gate_empty_conflict_and_zero_threshold():
    assert verify('Price?', []).reason == 'no_candidates'
    hits = [('a', QUARTZ), ('b', 'The Quartz shelf holds 50 samples.')]
    assert verify('How many samples does the Quartz shelf hold?', hits).reason == 'conflicting_evidence'
    assert not verify('Who repaired it?', [('a', QUARTZ)], 0).supported


def test_calibration():
    assert choose_threshold([(.9, True), (.5, False)]) == .9
    assert choose_threshold([(1, False), (.5, True)], 0) == float('inf')
    with pytest.raises(ValueError):
        choose_threshold([(1, True)])


def test_route_and_config():
    assert route('Status of Rainbird-42?')[0] == .8 and route('What is kept?')[0] == .5
    with pytest.raises(ValueError):
        Config(sparse_weight=2)


def test_pipeline_filters_and_trace():
    bm25 = BM25([chunk('a', QUARTZ), chunk('b', QUARTZ, 'b.txt')])
    hits, verdict, trace = Pipeline(Config(mode='sparse'), bm25).run(
        'How many samples does the Quartz shelf hold?', source='b.txt')
    assert [c.id for c in hits] == ['b'] and verdict.evidence_ids == ('b',)
    assert trace['dense'] == [] and QUARTZ not in str(trace)


def test_pipeline_reranker_fallback():
    cfg = Config(mode='sparse', rerank=True)
    hits, _, trace = Pipeline(cfg, BM25([chunk('a', QUARTZ)]), reranker=PairReranker(Fake([]))).run('Quartz shelf?')
    assert hits and trace['fallback'] and trace['reranked'] == trace['fused']


def test_dense_mode_needs_index():
    with pytest.raises(ValueError):
        Pipeline(Config(), BM25([chunk('a', QUARTZ)]))


def test_citations():
    assert checked('It holds 42 [S1].', [QUARTZ])
    assert not checked('It holds 99 [S1].', [QUARTZ])
    assert not checked('It holds 42 [S2].', [QUARTZ])
    assert not checked('It holds 42.', [QUARTZ])


def test_answer_abstain_and_offline_ollama(monkeypatch):
    import requests
    from rag.v4 import citations

    def down(*_):
        raise requests.ConnectionError
    monkeypatch.setattr(citations, 'ollama_answer', down)
    c = [chunk('a', QUARTZ)]
    good = verify('How many samples does the Quartz shelf hold?', [('a', QUARTZ)])
    assert answer('q', c, good, 'm')[1] == 'extractive'
    assert answer('q', c, verify('Price of Quartz?', [('a', QUARTZ)]))[1] == 'abstain'
