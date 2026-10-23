"""Fetch and verify the three public PDFs used by questions.json."""

import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory

import requests


BASE = 'https://nvlpubs.nist.gov/nistpubs/FIPS/'
DOCUMENTS = {
    'fips-180-4.pdf': (
        'NIST.FIPS.180-4.pdf',
        '0455b406d89648d20cbde375561e19c245b9815e894164c2670772e3d54deb82',
    ),
    'fips-197.pdf': (
        'NIST.FIPS.197-upd1.pdf',
        '62c86eb567f13edb8f71826e985da870b04ef6381634f303cdb16e84d47becd1',
    ),
    'fips-202.pdf': (
        'NIST.FIPS.202.pdf',
        '1592607831ff0908cc590632ce371c6c95e94025bb1a0c8ae90a4d0ec1ed025e',
    ),
}


def main():
    root = Path(__file__).resolve().parents[1] / 'raw'
    root.mkdir(exist_ok=True)
    for name, (filename, checksum) in DOCUMENTS.items():
        path = root / name
        if path.exists():
            if hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
                raise SystemExit(f'Unexpected SHA-256 for existing file {path}')
        else:
            with requests.get(BASE + filename, timeout=60) as response:
                response.raise_for_status()
                if hashlib.sha256(response.content).hexdigest() != checksum:
                    raise SystemExit(f'Unexpected SHA-256 for downloaded file {filename}')
                with TemporaryDirectory(dir=root) as directory:
                    downloaded = Path(directory) / 'download.part'
                    downloaded.write_bytes(response.content)
                    downloaded.replace(path)
        print(f'Verified {name}')


if __name__ == '__main__':
    main()
