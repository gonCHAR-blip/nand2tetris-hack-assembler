#!/usr/bin/env python3
"""Восстановление больших эталонных файлов Pong из проверяемого архива."""

import base64
import hashlib
import io
from pathlib import Path
from zipfile import ZipFile


TESTS_DIR = Path(__file__).resolve().parent
DATA_DIR = TESTS_DIR / "data" / "pong"
ARCHIVE_SHA256 = "a65acadc6e8aee49c46837a45700ee0419e56ad71cf6f4ec434aeb80e82c6add"
FILE_HASHES = {
    "asm/Pong.asm": "82d23de002f07d4b3476d3f717501c441b17cbe7d3219787a008970969544fb7",
    "asm/PongL.asm": "1f33d20be63ae8e3396c5fb3ea223ebb935b934a91fd34695affdd4f51d8e4e9",
    "hack/Pong.hack": "ffbecabbb808f88f37189424dd428a6fcd0890b4544897836729c3e05dcc94fb",
    "hack/PongL.hack": "ffbecabbb808f88f37189424dd428a6fcd0890b4544897836729c3e05dcc94fb",
}


def restore_pong() -> None:
    """Восстановить четыре файла Pong и проверить их контрольные суммы."""
    part_paths = sorted(DATA_DIR.glob("part*"))
    if not part_paths:
        raise RuntimeError(f"Pong fixture data is missing in {DATA_DIR}")

    encoded = "".join(
        "".join(path.read_text(encoding="ascii").split())
        for path in part_paths
    )
    data = base64.b64decode(encoded, validate=True)
    actual_archive_hash = hashlib.sha256(data).hexdigest()
    if actual_archive_hash != ARCHIVE_SHA256:
        raise RuntimeError(
            f"Pong fixture archive SHA-256 mismatch: {actual_archive_hash}"
        )

    with ZipFile(io.BytesIO(data)) as archive:
        if set(archive.namelist()) != set(FILE_HASHES):
            raise RuntimeError("Unexpected files in the Pong fixture archive")
        archive.extractall(TESTS_DIR)

    for relative_path, expected_hash in FILE_HASHES.items():
        path = TESTS_DIR / relative_path
        actual_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual_hash != expected_hash:
            raise RuntimeError(f"Restored file SHA-256 mismatch: {path}")


if __name__ == "__main__":
    restore_pong()
    print("OK: Pong fixtures restored and verified")
