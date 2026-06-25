from pydantic import ValidationError

from app.schemas.rulebook_schema import Metadata, Rule, Rulebook


def valid_rule(**overrides) -> Rule:
    payload = {
        "rule_id": "REQ_001",
        "category": "submission_requirement",
        "name": "Complete application required",
        "description": "Submission must include application, FEIN/SSN, and MC/Docket number.",
        "rule_type": "document_required",
        "field": "documents.application",
        "operator": "exists",
        "value": True,
        "action_if_failed": "request_more_info",
        "severity": "high",
        "message": "Submission must include complete application with FEIN/SSN and MC/Docket number.",
        "raw_text": "Complete submission required: application with FEIN/SSN and MC/Docket number.",
        "confidence": 0.92,
        "source_section": "submission_requirements",
    }
    payload.update(overrides)
    return Rule(**payload)


def test_rule_schema_validation_accepts_executable_rule_shape() -> None:
    rule = valid_rule()

    assert rule.rule_id == "REQ_001"
    assert rule.action_if_failed == "request_more_info"
    assert rule.value is True


def test_rulebook_schema_validation_accepts_expected_shape() -> None:
    rule = valid_rule()

    rulebook = Rulebook(
        rulebook_version="2026.06.25-001",
        program="Knight Specialty Insurance Company Trucking Program",
        carrier="Knight Specialty Insurance Company",
        source_file="Knight_Guideline(Mockup).docx",
        source_hash="a" * 64,
        generated_at="2026-06-25T10:00:00Z",
        rules=[rule],
    )
    metadata = Metadata(
        version="2026.06.25-001",
        source_file="Knight_Guideline(Mockup).docx",
        source_hash="a" * 64,
        rule_count=1,
        categories=["submission_requirement"],
        is_latest=True,
        created_at="2026-06-25T10:00:00Z",
    )

    assert rulebook.rulebook_version == "2026.06.25-001"
    assert rulebook.rules[0].operator == "exists"
    assert metadata.categories == ["submission_requirement"]


def test_rule_schema_validation_rejects_invalid_severity() -> None:
    try:
        valid_rule(severity="block")
    except ValidationError as exc:
        assert "severity" in str(exc)
    else:
        raise AssertionError("Expected invalid severity to raise ValidationError")


def test_rule_schema_validation_rejects_missing_required_message() -> None:
    payload = valid_rule().model_dump()
    del payload["message"]

    try:
        Rule(**payload)
    except ValidationError as exc:
        assert "message" in str(exc)
    else:
        raise AssertionError("Expected missing message to raise ValidationError")
