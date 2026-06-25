import re

from app.services.version_service import VersionService


def test_generate_version_uses_utc_timestamp_format() -> None:
    version = VersionService.generate_version()

    assert re.match(r"^\d{4}\.\d{2}\.\d{2}-\d{6}$", version)


def test_validate_version_accepts_manual_sequence_version() -> None:
    assert VersionService.validate_version("2026.06.25-001") == "2026.06.25-001"


def test_validate_version_rejects_invalid_version() -> None:
    try:
        VersionService.validate_version("latest")
    except ValueError as exc:
        assert "Invalid version" in str(exc)
    else:
        raise AssertionError("Expected invalid version to raise ValueError")
