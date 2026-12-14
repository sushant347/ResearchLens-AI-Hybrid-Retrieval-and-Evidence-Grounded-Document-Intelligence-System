"""Assemble the expanded Week 2 benchmark without modifying data/raw."""

from pathlib import Path
from tempfile import TemporaryDirectory


SHARED = (
    'evaluation_notes.txt', 'fips-180-4.pdf', 'fips-197.pdf', 'fips-202.pdf',
    'rag_notes.txt', 'security_notes.txt',
)
EXAMPLES = ('intake-scan.pdf', 'layout-notebook.pdf', 'station-handover.docx')


def main():
    data = Path(__file__).resolve().parents[1]
    destination = data.parent / 'artifacts' / 'week02' / 'corpus'
    files = [data / 'raw' / name for name in SHARED]
    files.extend(data / 'week02' / name for name in EXAMPLES)
    missing = [str(path) for path in files if not path.is_file()]
    if missing:
        raise SystemExit(f'Missing benchmark inputs {missing}. Run data/eval/fetch_corpus.py first.')
    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as temporary:
        for source in files:
            content = source.read_bytes()
            target = destination / source.name
            if target.is_file() and target.read_bytes() == content:
                continue
            staged = Path(temporary) / source.name
            staged.write_bytes(content)
            staged.replace(target)
    print(f'Prepared {len(files)} benchmark documents in {destination}')


if __name__ == '__main__':
    main()
