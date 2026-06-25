import json

from app.services.llm_rule_extractor import LLMRuleExtractor


class FakeResponse:
    def __init__(self, output_text: str) -> None:
        self.output_text = output_text


class FakeResponses:
    def __init__(self, output_text: str) -> None:
        self.output_text = output_text
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return FakeResponse(self.output_text)


class FakeClient:
    def __init__(self, output_text: str) -> None:
        self.responses = FakeResponses(output_text)


def test_llm_rule_extractor_validates_model_output() -> None:
    payload = {
        "rules": [
            {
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
        ]
    }
    fake_client = FakeClient(json.dumps(payload))

    rules = LLMRuleExtractor(client=fake_client).extract(
        source_text="Complete submission required: application with FEIN/SSN and MC/Docket number.",
        source_file="guidelines.pdf.txt",
    )

    assert rules[0].field == "documents.application"
    assert fake_client.responses.calls[0]["text"]["format"]["type"] == "json_schema"


def test_llm_rule_extractor_rejects_invalid_model_output() -> None:
    fake_client = FakeClient('{"rules": [{"severity": "bad"}]}')

    try:
        LLMRuleExtractor(client=fake_client).extract(source_text="bad", source_file="bad.txt")
    except RuntimeError as exc:
        assert "invalid rulebook extraction JSON" in str(exc)
    else:
        raise AssertionError("Expected invalid LLM output to raise RuntimeError")
