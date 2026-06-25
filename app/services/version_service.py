from __future__ import annotations

import re

from app.utils.time_utils import utc_now


VERSION_PATTERN = re.compile(r"^\d{4}\.\d{2}\.\d{2}-(?:\d{3}|\d{6})$")


class VersionService:
    @staticmethod
    def generate_version() -> str:
        return utc_now().strftime("%Y.%m.%d-%H%M%S")

    @staticmethod
    def validate_version(version: str) -> str:
        if not VERSION_PATTERN.match(version):
            raise ValueError(
                "Invalid version. Expected YYYY.MM.DD-HHMMSS or YYYY.MM.DD-001 style format."
            )
        return version
