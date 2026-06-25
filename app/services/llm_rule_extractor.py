from __future__ import annotations

import json
import os

from pydantic import ValidationError

from app.schemas.rulebook_schema import ExtractedRules, Rule


DEFAULT_OPENAI_MODEL = "gpt-4.1-mini"
MAX_SOURCE_CHARS = 120_000


class LLMRuleExtractor:
    def __init__(self, model: str | None = None, client=None) -> None:
        self.model = model or os.getenv("OPENAI_MODEL", DEFAULT_OPENAI_MODEL)
        self.client = client or self._build_client()

    def extract(self, source_text: str, source_file: str | None = None) -> list[Rule]:
        response_text = self._call_model(source_text=source_text, source_file=source_file)
        try:
            payload = json.loads(response_text)
            extracted = ExtractedRules.model_validate(payload)
        except (json.JSONDecodeError, ValidationError) as exc:
            raise RuntimeError(f"LLM returned invalid rulebook extraction JSON: {exc}") from exc

        if not extracted.rules:
            raise RuntimeError("LLM did not extract any rules from the source file.")
        return extracted.rules

    @staticmethod
    def _build_client():
        if not os.getenv("OPENAI_API_KEY"):
            raise ValueError("OPENAI_API_KEY is required for LLM rule generation.")
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise RuntimeError("openai package is required for LLM rule generation.") from exc
        return OpenAI()

    def _call_model(self, source_text: str, source_file: str | None) -> str:
        trimmed_source = source_text[:MAX_SOURCE_CHARS]
        if len(source_text) > MAX_SOURCE_CHARS:
            trimmed_source += "\n\n[Source truncated for extraction. Split the file for full extraction.]"

        schema = ExtractedRules.model_json_schema()
        response = self.client.responses.create(
            model=self.model,
            input=[
                {
                    "role": "system",
                    "content": (
                        "You extract machine-readable underwriting rules from messy guideline files. "
                        "Return only rules that are supported by source text. Normalize fields to snake_case. "
                        "Use operators from the schema only. Use severity decline, refer, approve, or info. "
                        "Set confidence based on clarity of the source text. Preserve the exact supporting "
                        "source sentence or clause in raw_text."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Source file: {source_file or 'unknown'}\n\n"
                        "Extract all underwriting eligibility, referral, limit, approval, and informational "
                        "rules from this source into the required JSON schema.\n\n"
                        f"{trimmed_source}"
                    ),
                },
            ],
            text={
                "format": {
                    "type": "json_schema",
                    "name": "underwriting_rule_extraction",
                    "schema": schema,
                    "strict": True,
                }
            },
        )

        output_text = getattr(response, "output_text", None)
        if output_text:
            return output_text
        return _extract_text_from_response(response)


def _extract_text_from_response(response) -> str:
    output = getattr(response, "output", None) or []
    text_parts: list[str] = []
    for item in output:
        for content in getattr(item, "content", []) or []:
            text = getattr(content, "text", None)
            if text:
                text_parts.append(text)
    if text_parts:
        return "".join(text_parts)
    raise RuntimeError("OpenAI response did not include output text.")
