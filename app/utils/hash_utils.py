from __future__ import annotations

import hashlib
from pathlib import Path


def calculate_sha256(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Source file does not exist: {path}")
    if not path.is_file():
        raise ValueError(f"Source path is not a file: {path}")

    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
