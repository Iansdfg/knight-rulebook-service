from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from app.schemas.rulebook_schema import Metadata, Rule, Rulebook
from app.services.deterministic_rule_extractor import DeterministicRuleExtractor
from app.services.file_reader import RuleFileReader
from app.services.llm_rule_extractor import LLMRuleExtractor
from app.services.version_service import VersionService
from app.utils.hash_utils import calculate_sha256
from app.utils.time_utils import utc_now_iso


PROGRAM_NAME = "Knight Specialty Insurance Company Trucking Program"
CARRIER_NAME = "Knight Specialty Insurance Company"


@dataclass(frozen=True)
class GeneratedRulebookResult:
    version: str
    rulebook: Rulebook
    metadata: Metadata
    rulebook_path: Path
    metadata_path: Path


class RulebookGenerator:
    def __init__(
        self,
        output_dir: Path | None = None,
        reader: RuleFileReader | None = None,
        generation_mode: str | None = None,
        extractor=None,
    ) -> None:
        self.output_dir = output_dir or Path(os.getenv("LOCAL_RULEBOOK_OUTPUT_DIR", "./generated_rulebooks"))
        self.reader = reader or RuleFileReader()
        self.generation_mode = generation_mode or os.getenv("RULEBOOK_GENERATION_MODE", "auto")
        self.extractor = extractor

    def generate(self, source_path: Path, version: str) -> GeneratedRulebookResult:
        VersionService.validate_version(version)
        source_path = source_path.expanduser()
        source_text = self.reader.read(source_path)
        if not source_text.strip():
            raise ValueError(f"Source file is empty: {source_path}")

        generated_at = utc_now_iso()
        source_hash = calculate_sha256(source_path)
        rules = self._extract_rules(source_text=source_text, source_file=source_path.name)

        rulebook = Rulebook(
            rulebook_version=version,
            program=PROGRAM_NAME,
            carrier=CARRIER_NAME,
            source_file=source_path.name,
            source_hash=source_hash,
            generated_at=generated_at,
            rules=rules,
        )
        metadata = Metadata(
            version=version,
            source_file=source_path.name,
            source_hash=source_hash,
            rule_count=len(rulebook.rules),
            categories=_categories_for_metadata(rulebook.rules),
            is_latest=True,
            created_at=generated_at,
        )

        version_dir = self.output_dir / version
        version_dir.mkdir(parents=True, exist_ok=True)
        rulebook_path = version_dir / "rulebook.json"
        metadata_path = version_dir / "metadata.json"

        rulebook_path.write_text(json.dumps(rulebook.model_dump(exclude_none=True), indent=2) + "\n", encoding="utf-8")
        metadata_path.write_text(json.dumps(metadata.model_dump(exclude_none=True), indent=2) + "\n", encoding="utf-8")

        return GeneratedRulebookResult(
            version=version,
            rulebook=rulebook,
            metadata=metadata,
            rulebook_path=rulebook_path,
            metadata_path=metadata_path,
        )

    def _extract_rules(self, source_text: str, source_file: str) -> list[Rule]:
        extractor = self.extractor or self._build_extractor()
        return extractor.extract(source_text=source_text, source_file=source_file)

    def _build_extractor(self):
        mode = self.generation_mode.lower()
        if mode not in {"auto", "llm", "deterministic"}:
            raise ValueError("Invalid generation mode. Expected auto, llm, or deterministic.")
        if mode == "deterministic":
            return DeterministicRuleExtractor()
        if mode == "llm":
            return LLMRuleExtractor()
        if os.getenv("OPENAI_API_KEY"):
            return LLMRuleExtractor()
        return DeterministicRuleExtractor()


def _categories_for_metadata(rules: list[Rule]) -> list[str]:
    categories: list[str] = []
    for rule in rules:
        if rule.category not in categories:
            categories.append(rule.category)
    return categories
