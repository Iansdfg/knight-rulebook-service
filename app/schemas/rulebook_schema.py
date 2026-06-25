from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


Category = Literal[
    "submission_requirement",
    "program_appetite",
    "eligibility",
    "vehicle_type",
    "driver_criteria",
    "driver_points",
    "driver_history",
    "prohibited_exposure",
    "selective_exposure",
    "coverage",
]
Operator = Literal[
    "exists",
    "in",
    "not_in",
    "contains_any",
    "not_contains_any",
    "==",
    "!=",
    ">=",
    "<=",
    ">",
    "<",
    "within_days",
    "requires_if",
]
ActionIfFailed = Literal["pass", "request_more_info", "escalate", "decline", "decline_or_escalate"]
Severity = Literal["low", "medium", "high", "critical"]
RuleValue = str | int | float | bool | list[str] | dict[str, Any]


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rule_id: str = Field(..., min_length=1)
    category: Category
    name: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    rule_type: str = Field(..., min_length=1)
    field: str = Field(..., min_length=1)
    operator: Operator
    value: RuleValue
    action_if_failed: ActionIfFailed
    severity: Severity
    message: str = Field(..., min_length=1)
    raw_text: str = Field(..., min_length=1)
    additional_condition: dict[str, Any] | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    source_section: str | None = None


class Rulebook(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rulebook_version: str = Field(..., min_length=1)
    program: str = Field(..., min_length=1)
    carrier: str = Field(..., min_length=1)
    source_file: str = Field(..., min_length=1)
    source_hash: str = Field(..., min_length=1)
    generated_at: str = Field(..., min_length=1)
    rules: list[Rule]

    @field_validator("source_hash")
    @classmethod
    def validate_source_hash(cls, value: str) -> str:
        if len(value) != 64:
            raise ValueError("source_hash must be a SHA256 hex digest")
        return value


class ExtractedRules(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rules: list[Rule]


class Metadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: str = Field(..., min_length=1)
    source_file: str = Field(..., min_length=1)
    source_hash: str = Field(..., min_length=1)
    rule_count: int = Field(..., ge=0)
    categories: list[Category]
    is_latest: bool
    created_at: str = Field(..., min_length=1)

    @field_validator("source_hash")
    @classmethod
    def validate_source_hash(cls, value: str) -> str:
        if len(value) != 64:
            raise ValueError("source_hash must be a SHA256 hex digest")
        return value
