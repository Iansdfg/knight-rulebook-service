# knight-rulebook-service

Local service for turning underwriting guideline files into executable rulebook JSON for `knight-underwriter-intelligence`, saving the output locally, and uploading immutable versions plus a `latest` pointer to S3.

## Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set AWS credentials using your normal local AWS flow, then update `.env` if needed:

```bash
AWS_REGION=us-east-1
RULEBOOK_BUCKET=knight-rulebooks-dev
LOCAL_RULEBOOK_OUTPUT_DIR=./generated_rulebooks
RULEBOOK_GENERATION_MODE=auto
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4.1-mini
```

`RULEBOOK_GENERATION_MODE` supports:

- `auto`: use the LLM when `OPENAI_API_KEY` is set, otherwise use deterministic local extraction.
- `llm`: require OpenAI LLM extraction.
- `deterministic`: use local deterministic extraction only.

## Run Locally

Generate a rulebook from a local source file:

```bash
python -m app.cli generate \
  --source 'rules/Knight_Guideline(Mockup).docx' \
  --version 2026.06.25-001
```

Generate with the LLM explicitly:

```bash
python -m app.cli generate \
  --source ./rules/knight_underwriting_guidelines.docx \
  --version 2026.06.25-001 \
  --mode llm
```

Generate deterministically from the Knight mockup rule catalog:

```bash
python -m app.cli generate \
  --source 'rules/Knight_Guideline(Mockup).docx' \
  --version 2026.06.25-001 \
  --mode deterministic
```

If `--version` is omitted, the service generates a UTC timestamp version in this format:

```text
YYYY.MM.DD-HHMMSS
```

Generated files are written to:

```text
./generated_rulebooks/{version}/rulebook.json
./generated_rulebooks/{version}/metadata.json
```

The reader supports `.txt`, `.md`, `.csv`, `.json`, `.yaml`, `.yml`, `.html`, `.rtf`, and `.docx` files. Unknown text-like extensions are also attempted as text. For `.docx`, put the source file under `./rules/` and pass its path with `--source`.

LLM extraction is implemented in `app/services/llm_rule_extractor.py`. The deterministic Knight mockup rule catalog remains isolated in `app/services/deterministic_rule_extractor.py` for offline development, tests, and MVP generation.

## Upload To S3

Upload an existing generated version:

```bash
python -m app.cli upload \
  --version 2026.06.25-001 \
  --bucket knight-rulebooks-dev
```

Generate and upload in one command:

```bash
python -m app.cli generate-and-upload \
  --source 'rules/Knight_Guideline(Mockup).docx' \
  --bucket knight-rulebooks-dev \
  --mode llm
```

Versioned S3 keys are immutable by default. Reusing an existing version fails unless `--force` is provided.

S3 output:

```text
s3://{bucket}/rulebooks/{version}/rulebook.json
s3://{bucket}/rulebooks/{version}/metadata.json
s3://{bucket}/rulebooks/latest/rulebook.json
s3://{bucket}/rulebooks/latest/metadata.json
```

The `latest` keys are always overwritten on upload because they are pointers to the newest uploaded version.

## Rulebook Contract

`rulebook.json`:

```json
{
  "rulebook_version": "2026.06.25-001",
  "program": "Knight Specialty Insurance Company Trucking Program",
  "carrier": "Knight Specialty Insurance Company",
  "source_file": "Knight_Guideline(Mockup).docx",
  "source_hash": "sha256-hash",
  "generated_at": "2026-06-25T10:00:00Z",
  "rules": [
    {
      "rule_id": "REQ_001",
      "category": "submission_requirement",
      "name": "Complete application required",
      "description": "Submission must include application, FEIN/SSN, and MC/Docket number.",
      "rule_type": "document_required",
      "field": "documents.application",
      "operator": "exists",
      "value": true,
      "action_if_failed": "request_more_info",
      "severity": "high",
      "message": "Submission must include complete application with FEIN/SSN and MC/Docket number.",
      "raw_text": "Complete submission required: application with FEIN/SSN and MC/Docket number.",
      "confidence": 0.98,
      "source_section": "submission_requirements"
    }
  ]
}
```

Every rule includes `rule_id`, `category`, `name`, `description`, `rule_type`, `field`, `operator`, `value`, `action_if_failed`, `severity`, `message`, and `raw_text`. Optional fields are `additional_condition`, `confidence`, and `source_section`.

`metadata.json`:

```json
{
  "version": "2026.06.25-001",
  "source_file": "Knight_Guideline(Mockup).docx",
  "source_hash": "sha256-hash",
  "rule_count": 24,
  "categories": [
    "submission_requirement",
    "program_appetite",
    "eligibility",
    "vehicle_type",
    "coverage",
    "driver_criteria",
    "driver_points",
    "driver_history",
    "prohibited_exposure",
    "selective_exposure"
  ],
  "is_latest": true,
  "created_at": "2026-06-25T10:00:00Z"
}
```

Supported categories are `submission_requirement`, `program_appetite`, `eligibility`, `vehicle_type`, `driver_criteria`, `driver_points`, `driver_history`, `prohibited_exposure`, `selective_exposure`, and `coverage`.

Supported operators are `exists`, `in`, `not_in`, `contains_any`, `not_contains_any`, `==`, `!=`, `>=`, `<=`, `>`, `<`, `within_days`, and `requires_if`.

Supported actions are `pass`, `request_more_info`, `escalate`, `decline`, and `decline_or_escalate`.

## Consumer S3 Helper

`knight-underwriter-intelligence` can read the latest rulebook by default or a specific immutable version when `rulebook_version` is provided:

```python
def get_rulebook_s3_key(version: str | None = None) -> str:
    if version:
        return f"rulebooks/{version}/rulebook.json"
    return "rulebooks/latest/rulebook.json"
```

This helper is also available from:

```python
from app.services.s3_uploader import get_rulebook_s3_key
```

Consumer behavior:

```python
rulebook_version = request.get("rulebook_version")
key = get_rulebook_s3_key(rulebook_version)
```

Use `rulebooks/latest/rulebook.json` when no version is provided, or `rulebooks/{version}/rulebook.json` for reproducible underwriting against a specific rulebook.

## Tests

```bash
pytest
```
