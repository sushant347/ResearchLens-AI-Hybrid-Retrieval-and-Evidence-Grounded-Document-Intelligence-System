import pytest

from scripts.check_evaluation_inputs import (
    page_counts,
    read,
    require_reference_pdfs,
    validate_rows,
)


def test_fresh_checkout_lists_missing_benchmark_files(tmp_path):
    questions = read("questions")
    with pytest.raises(FileNotFoundError, match="fetch_corpus.py") as error:
        require_reference_pdfs(tmp_path, questions)
    for name in ("fips-180-4.pdf", "fips-197.pdf", "fips-202.pdf"):
        assert name in str(error.value)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("suite", ["questions", "week02"])
def test_page_past_end(suite):
    rows = read(suite)
    limits = page_counts(["raw", "week02"])
    pdf = next(k for k in limits if k.endswith(".pdf"))
    if suite == "questions":
        rows[0]["relevant"] = [[pdf, limits[pdf] + 1]]
    else:
        rows[0]["gold"][0].update(source="rag_notes.txt", page=2)
    with pytest.raises(ValueError, match="invalid source locator"):
        validate_rows(suite, rows, limits)
