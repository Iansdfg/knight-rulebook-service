import json
from pathlib import Path

from app.schemas.rulebook_schema import Rule
from app.services.rulebook_generator import RulebookGenerator


REQUIRED_RULE_IDS = {
    "REQ_001",
    "REQ_002",
    "REQ_003",
    "REQ_004",
    "REQ_005",
    "APPETITE_001",
    "ELIG_001",
    "ELIG_002",
    "VEHICLE_001",
    "COVERAGE_001",
    "COVERAGE_002",
    "DRIVER_001",
    "DRIVER_002",
    "DRIVER_003",
    "DRIVER_004",
    "DRIVER_005",
    "DRIVER_POINTS_001",
    "DRIVER_POINTS_002",
    "DRIVER_HISTORY_001",
    "DRIVER_HISTORY_002",
    "EXPOSURE_001",
    "SELECTIVE_001",
    "SELECTIVE_002",
    "SELECTIVE_003",
}

REQUIRED_RULE_FIELDS = {
    "rule_id",
    "category",
    "name",
    "description",
    "rule_type",
    "field",
    "operator",
    "value",
    "action_if_failed",
    "severity",
    "message",
    "raw_text",
}


class FakeExtractor:
    def extract(self, source_text: str, source_file: str | None = None) -> list[Rule]:
        return [
            Rule(
                rule_id="REQ_001",
                category="submission_requirement",
                name="Complete application required",
                description="Submission must include application, FEIN/SSN, and MC/Docket number.",
                rule_type="document_required",
                field="documents.application",
                operator="exists",
                value=True,
                action_if_failed="request_more_info",
                severity="high",
                message="Submission must include complete application with FEIN/SSN and MC/Docket number.",
                raw_text="Complete submission required: application with FEIN/SSN and MC/Docket number.",
                confidence=0.95,
                source_section="submission_requirements",
            )
        ]


def test_local_rulebook_generation_creates_rulebook_and_metadata(tmp_path: Path) -> None:
    source = tmp_path / "Knight_Guideline(Mockup).docx.txt"
    source.write_text("Knight trucking guideline with IFTA reports and driver criteria.", encoding="utf-8")

    result = RulebookGenerator(output_dir=tmp_path / "generated", generation_mode="deterministic").generate(
        source_path=source,
        version="2026.06.25-001",
    )

    assert result.rulebook_path.exists()
    assert result.metadata_path.exists()
    assert result.rulebook.rulebook_version == "2026.06.25-001"
    assert result.rulebook.program == "Knight Specialty Insurance Company Trucking Program"
    assert result.rulebook.carrier == "Knight Specialty Insurance Company"

    rulebook_json = json.loads(result.rulebook_path.read_text(encoding="utf-8"))
    metadata_json = json.loads(result.metadata_path.read_text(encoding="utf-8"))

    assert rulebook_json["rulebook_version"] == "2026.06.25-001"
    assert metadata_json["rule_count"] == len(rulebook_json["rules"])
    assert metadata_json["is_latest"] is True


def test_generated_rule_count_is_at_least_24_and_includes_required_rule_ids(tmp_path: Path) -> None:
    source = tmp_path / "Knight_Guideline(Mockup).docx.txt"
    source.write_text("Knight Specialty Insurance Company Trucking Program. IFTA. CDL.", encoding="utf-8")

    result = RulebookGenerator(output_dir=tmp_path / "generated", generation_mode="deterministic").generate(
        source_path=source,
        version="2026.06.25-002",
    )

    rule_ids = {rule.rule_id for rule in result.rulebook.rules}
    assert len(result.rulebook.rules) >= 24
    assert REQUIRED_RULE_IDS.issubset(rule_ids)


def test_all_generated_rules_include_required_fields(tmp_path: Path) -> None:
    source = tmp_path / "Knight_Guideline(Mockup).docx.txt"
    source.write_text("Knight Specialty trucking guideline.", encoding="utf-8")

    result = RulebookGenerator(output_dir=tmp_path / "generated", generation_mode="deterministic").generate(
        source_path=source,
        version="2026.06.25-003",
    )

    for rule in result.rulebook.rules:
        dumped = rule.model_dump(exclude_none=True)
        assert REQUIRED_RULE_FIELDS.issubset(dumped)


def test_metadata_generation_includes_categories(tmp_path: Path) -> None:
    source = tmp_path / "Knight_Guideline(Mockup).docx.txt"
    source.write_text("Knight Specialty Insurance Company Trucking Program.", encoding="utf-8")

    result = RulebookGenerator(output_dir=tmp_path / "generated", generation_mode="deterministic").generate(
        source_path=source,
        version="2026.06.25-004",
    )

    assert result.metadata.version == result.rulebook.rulebook_version
    assert result.metadata.source_hash == result.rulebook.source_hash
    assert result.metadata.rule_count == len(result.rulebook.rules)
    assert "submission_requirement" in result.metadata.categories
    assert "selective_exposure" in result.metadata.categories


def test_rulebook_generation_can_use_injected_llm_extractor(tmp_path: Path) -> None:
    source = tmp_path / "guidelines.anything"
    source.write_text("This can be a vendor-specific text export.", encoding="utf-8")

    result = RulebookGenerator(
        output_dir=tmp_path / "generated",
        generation_mode="llm",
        extractor=FakeExtractor(),
    ).generate(source_path=source, version="2026.06.25-005")

    assert result.rulebook.rules[0].rule_id == "REQ_001"
    assert result.rulebook.rules[0].severity == "high"
