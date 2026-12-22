import pytest

from rag.v4.citations import checked, answer
from rag.v4.contracts import Config, RERANKER_REVISION
from rag.v4.query_analysis import analyze, route
from rag.v4.pipeline import Pipeline
from rag.v4.reranker import PairReranker
from rag.v3.sparse import BM25
from rag.v4.evidence import verify
from test_week04 import chunk


@pytest.mark.parametrize('question, passage, expected', [
    ('How many people can sit in the Aspen room?', 'The Aspen room seats 32 visitors.', True),
    ('How many people can the Aspen room accommodate?', 'The Aspen room seats 32 visitors.', True),
    ('What temperature is the freezer held at?', 'The freezer is held at 4 degrees Celsius.', True),
    ('What is the weight of the Aspen room?', 'The Aspen room seats 32 visitors.', False),
    ('How many beds does the West clinic have?', 'The East clinic has 9 beds.', False),
    ('How many beds does the West clinic have?', 'The West clinic opened. The East clinic has 9 beds.', False),
    ('Who repaired the generator?', 'The generator was repaired on Sunday.', False),
    ('How many samples does the tray hold?', 'The tray holds samples and weighs 42 kg.', False),
    ('Does the tray hold 42 samples?', 'The tray holds samples and weighs 42 kg.', False),
    ('Is the tube red?', 'The blue tube has a red label.', False),
    ('When was the scanner installed?', 'The scanner was installed in March 2024.', True),
    ('How many beds does the clinic have and who manages it?', 'The clinic has 9 beds.', False),
])
def test_evidence_slots(question, passage, expected):
    assert verify(question, [('a', passage)], .8).supported is expected


def test_yes_no_preserves_numeric_polarity_and_citations():
    item = chunk('a', 'The Aspen room seats 32 visitors.')
    verdict = verify('Does the Aspen room seat 40 visitors?', [('a', item.text)])
    assert verdict.supported and verdict.yes_no == 'No'
    text, mode = answer('q', [item], verdict)
    assert mode == 'extractive' and text.startswith('No.') and '[S1]' in text
    assert verify('Does the Aspen room seat 32 visitors?', [('a', item.text)]).yes_no == 'Yes'


@pytest.mark.parametrize('claim, accepted', [
    ('The Aspen room seats 32 visitors [S1].', True),
    ('The Aspen room accommodates 32 people [S1].', True),
    ('The Aspen room costs 32 dollars [S1].', False),
    ('The Aspen room weighs 32 kg [S1].', False),
    ('The Aspen room is waterproof [S1].', False),
    ('The Aspen room seats 32 visitors and is waterproof [S1].', False),
    ('The Aspen room does not seat 32 visitors [S1].', False),
    ('The Aspen room seats 42 visitors [S1].', False),
    ('The Aspen room seats 32 visitors [S2].', False),
])
def test_claim_specific_citations(claim, accepted):
    assert checked(claim, ['The Aspen room seats 32 visitors.']) is accepted


def test_claim_rejects_number_from_unrelated_citation():
    evidence = ['The tray holds 9 samples.', 'The tank holds 12 liters.']
    assert not checked('The tray holds 12 liters [S1][S2].', evidence)
    assert checked('The tray holds 9 samples [S1]. The tank holds 12 liters [S2].', evidence)
    assert not checked('The tray holds 9 samples [S1][S2].', evidence)
    assert not checked('The tray holds 9 samples [S1][S2].',
                       ['The tray holds 9 samples.', 'The tray holds 12 samples.'])


def test_signed_temperatures_are_distinct_facts():
    passage = 'The freezer is held at -18 degrees Celsius.'
    assert checked('The freezer is held at -18 degrees Celsius [S1].', [passage])
    assert not checked('The freezer is held at 18 degrees Celsius [S1].', [passage])
    assert verify('Is the freezer held at 18 degrees Celsius?', [('a', passage)]).yes_no == 'No'


@pytest.mark.parametrize('changes', [
    {'threshold': -1}, {'threshold': float('nan')}, {'threshold': 1.01},
    {'constant': float('inf')}, {'constant': 0}, {'depth': True}, {'top_k': 0},
    {'sparse_weight': -.1}, {'reranker_revision': 'main'}, {'cosine_threshold': 1.1},
    {'gate_profile': 'cosine'}, {'rerank': 'yes'},
])
def test_invalid_configuration(changes):
    with pytest.raises(ValueError):
        Config(**changes)


def test_profiles_and_pinned_model():
    stable = Config.load('configs/week04.json')
    assert stable.mode == 'sparse' and stable.gate_profile == 'cosine'
    assert stable.cosine_threshold == .375
    experiment = Config.load('configs/week04_experimental.json')
    assert experiment.gate_profile == 'verifier'
    assert experiment.reranker_revision == RERANKER_REVISION


@pytest.mark.parametrize('question, reason', [
    ('What is Rainbird-42?', 'identifier_or_quote'),
    ('What does "source code" mean?', 'identifier_or_quote'),
    ('How many trays hold 12 kg?', 'numeric_or_date'),
    ('When was it installed?', 'numeric_or_date'),
    ('What changed in 2025?', 'numeric_or_date'),
    ('Who installed it and when was it checked?', 'multipart'),
    ('What is the procedure?', 'default'),
    ('How does the device operate?', 'default'),
    ('How long does it run?', 'default'),
    ('Who manages the archive?', 'default'),
])
def test_query_routing_features(question, reason):
    assert route(question)[1] == reason
    assert analyze(question)['question_type']


def test_reranking_truncation_preserves_candidate_order():
    class Model:
        max_length = 2
        tokenizer = staticmethod(lambda *args, **kwargs: {'input_ids': [1, 2, 3]})

        @staticmethod
        def predict(*args, **kwargs):
            raise AssertionError('oversized pair must not be silently truncated')

    candidate = chunk('a', 'The Aspen room seats 32 visitors.')
    pipe = Pipeline(Config(mode='sparse', rerank=True), BM25([candidate]), reranker=PairReranker(Model()))
    hits, _, trace = pipe.run('How many visitors does Aspen seat?')
    assert hits[0].id == 'a'
    assert trace['truncation'] == {'a': True}
    assert trace['fallback'] and trace['branches']['sparse'][0]['rank'] == 1
    assert trace['union'] == ['a']
