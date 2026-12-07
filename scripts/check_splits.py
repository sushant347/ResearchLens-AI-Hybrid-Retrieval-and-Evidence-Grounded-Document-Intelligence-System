"""Check development and exposed confirmatory labels without opening private tests."""

import unicodedata

from scripts.check_evaluation_inputs import read


def normalized(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def check_split(dev, test):
    for rows, split in ((dev, "dev"), (test, "test")):
        if not rows or any(row["split"] != split for row in rows):
            raise ValueError(f"Incorrect {split} split membership")
    for field in ("id", "family", "question"):
        seen = {normalized(row[field]) for row in dev}
        if any(normalized(row[field]) in seen for row in test):
            raise ValueError(f"Week 5 overlap in {field}")


def verify():
    check_split(
        read("week05_dev") + read("week05_recovery"), read("week05_confirmatory")
    )


if __name__ == "__main__":
    verify()
