import re

IDENTIFIER = re.compile(r'\b[A-Za-z]+[-_]?\d[\w-]*\b')


def route(question, default=.5, identifier=.8):
    """Return (sparse_weight, reason). Uses only the question text."""
    if IDENTIFIER.search(question) or re.search(r'"[^"]+"', question):
        return identifier, 'identifier_or_quote'
    return default, 'default'
