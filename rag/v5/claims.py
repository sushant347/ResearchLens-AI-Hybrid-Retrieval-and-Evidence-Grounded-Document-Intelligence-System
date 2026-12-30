"""Allow only complete, individually cited evidence quotations."""
import re

from rag.generation import ABSTAIN


def validate_response(verdict, generated=None):
    if not verdict["accepted"]:
        return ABSTAIN, "abstain"
    fallback = verdict["answer"]
    if generated is None:
        return fallback, "extractive"
    expected = fallback.splitlines()
    lines = generated.strip().splitlines()
    if len(lines) != len(expected):
        return fallback, "incomplete_or_extra"
    for i, (claim, reference) in enumerate(zip(lines, expected), 1):
        if re.findall(r"\[S(\d+)\]", claim) != [str(i)]:
            return fallback, "invalid_citation"
        if " ".join(claim.split()) != " ".join(reference.split()):
            return fallback, "unsupported_claim"
    return generated.strip(), "validated_quotes"
