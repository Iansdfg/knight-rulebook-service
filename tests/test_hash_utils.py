from pathlib import Path

from app.utils.hash_utils import calculate_sha256


def test_calculate_sha256(tmp_path: Path) -> None:
    source = tmp_path / "rules.txt"
    source.write_text("operation radius <= 500", encoding="utf-8")

    assert calculate_sha256(source) == "4bb4094ffcb413dae82abd501121a0ad035ec740f185e14ef39489527072813e"
