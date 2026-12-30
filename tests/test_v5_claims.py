import pytest

from rag.v5.claims import validate_response

TEXT = "Cedar measures -8 degrees Celsius. [S1]\nRita manages Elm. [S2]"
VERDICT = dict(answer=TEXT, accepted=True)


@pytest.mark.parametrize("bad", [
    TEXT.replace("-8", "8"), TEXT.replace("-8", "-9"), TEXT.replace("Celsius", "kg"),
    TEXT.replace("Rita", "Cedar"), TEXT.replace("manages", "repairs"),
    TEXT.replace("manages", "does not manage"), TEXT.replace("S2", "S1"),
    TEXT.replace("S2", "S0"), TEXT.splitlines()[0], TEXT + " Extra fact. [S1]",
    TEXT.replace("Elm.", "Elm and sells 8 bags."), TEXT.replace("Elm", "Cedar"),
])
def test_reject_mutations(bad):
    answer, reason = validate_response(VERDICT, bad)
    assert answer == TEXT and reason != "validated_quotes"


def test_complete_quotes():
    assert validate_response(VERDICT, TEXT) == (TEXT, "validated_quotes")
    assert validate_response(dict(accepted=False), TEXT)[1] == "abstain"
