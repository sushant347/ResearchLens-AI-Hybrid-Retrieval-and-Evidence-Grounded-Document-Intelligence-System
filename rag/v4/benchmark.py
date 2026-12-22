"""Validate frozen evidence labels and detect split leakage."""

from itertools import product

from evaluate_v2 import validate_questions
from rag.v3.sparse import tokenize


def validate(cases, pages):
    if not cases or not isinstance(cases, list):
        raise ValueError('benchmark must be a nonempty question array')
    ids, normalized = set(), set()
    modern = any('unsupported_reason' in case for case in cases)
    for case in cases:
        keys = ('id', 'split', 'question', 'answerable', 'required_evidence')
        if any(key not in case for key in keys):
            raise ValueError('benchmark case is missing required fields')
        question = ' '.join(case['question'].casefold().split())
        if case['id'] in ids or not question or question in normalized:
            raise ValueError('duplicate benchmark ID or question')
        ids.add(case['id'])
        normalized.add(question)
        if case['split'] not in ('dev', 'test') or type(case['answerable']) is not bool:
            raise ValueError('invalid split or answerability flag')
        if not isinstance(case['required_evidence'], list) or bool(case['required_evidence']) != case['answerable']:
            raise ValueError('required evidence disagrees with answerability')
        for group in case['required_evidence']:
            if not group.get('source') or not group.get('phrase') or type(group.get('page')) is not int or group['page'] <= 0:
                raise ValueError('invalid source/page/phrase evidence label')
            if modern and not group.get('evidence_id'):
                raise ValueError('versioned benchmark needs stable evidence IDs')
        if modern and (not case.get('family') or not case.get('category') or
                       not case['answerable'] and not case.get('unsupported_reason')):
            raise ValueError('versioned benchmark needs category, family and unsupported reason')
    dev = [c for c in cases if c['split'] == 'dev']
    test = [c for c in cases if c['split'] == 'test']
    if {c.get('family') for c in dev if c.get('family')} & {c.get('family') for c in test if c.get('family')}:
        raise ValueError('document-family overlap between splits')
    validate_questions([dict(id=c['id'], gold=c['required_evidence']) for c in cases], pages)
    near_duplicates = []
    for left, right in product(dev, test):
        a, b = set(tokenize(left['question'])), set(tokenize(right['question']))
        similarity = len(a & b) / len(a | b) if a | b else 0.
        if similarity >= .9:
            near_duplicates.append(dict(dev=left['id'], test=right['id'], jaccard=similarity))
    return dict(cases=len(cases), dev=len(dev), test=len(test),
                near_duplicate_warnings=near_duplicates, versioned=modern)
