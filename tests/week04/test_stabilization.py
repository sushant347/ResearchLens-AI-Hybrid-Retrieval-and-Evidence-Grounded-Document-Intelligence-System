import pytest

from rag.v4.citations import checked, answer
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
