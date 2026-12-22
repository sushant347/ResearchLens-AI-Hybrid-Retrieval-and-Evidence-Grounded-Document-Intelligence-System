import re

from .evidence import terms

IDENTIFIER = re.compile(r'\b[A-Za-z]+[-_]?\d[\w-]*\b')


def analyze(question, first_candidate=None):
    wanted = terms(question)
    return dict(identifier=bool(IDENTIFIER.search(question)),
                quoted=bool(re.search(r'"[^"]+"', question)),
                numeric=bool(re.search(r'\b\d+(?:\.\d+)?\b', question)),
                units=bool(re.search(r'\b(?:kg|grams?|minutes?|hours?|liters?|degrees|dollars|rupees)\b', question, re.I)),
                date=bool(re.search(r'\b(?:19|20)\d\d\b|\b(?:when|date|year)\b', question, re.I)),
                question_type=question.strip().split()[0].casefold() if question.strip() else 'empty',
                multipart=bool(re.search(r'\band\s+(?:what|who|when|where|how|which)\b', question, re.I)),
                lexical_overlap=(len(wanted & terms(first_candidate)) / len(wanted)
                                 if wanted and first_candidate else None))


def route(question, default=.5, identifier=.8, features=None):
    """Return (sparse_weight, reason) based on observable query features."""
    features = features or analyze(question)
    if features['identifier'] or features['quoted']:
        return identifier, 'identifier_or_quote'
    if features['multipart']:
        return default, 'multipart'
    if features['numeric'] or features['units'] or features['date']:
        return .7, 'numeric_or_date'
    if features['lexical_overlap'] is not None and features['lexical_overlap'] >= .85:
        return .7, 'high_lexical_overlap'
    return default, 'default'
