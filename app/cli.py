from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv
from pydantic import ValidationError

from app.services.rulebook_generator import RulebookGenerator
from app.services.s3_uploader import S3Uploader
from app.services.version_service import VersionService


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="knight-rulebook-service",
        description="Generate and upload machine-readable underwriting rulebooks.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    generate = subparsers.add_parser("generate", help="Generate a local rulebook.")
    generate.add_argument("--source", required=True, help="Path to local source rule file.")
    generate.add_argument("--version", help="Immutable rulebook version.")
    generate.add_argument(
        "--mode",
        choices=["auto", "llm", "deterministic"],
        help="Rule extraction mode. Defaults to RULEBOOK_GENERATION_MODE or auto.",
    )

    upload = subparsers.add_parser("upload", help="Upload an existing generated rulebook.")
    upload.add_argument("--version", required=True, help="Generated rulebook version to upload.")
    upload.add_argument("--bucket", help="S3 bucket name. Defaults to RULEBOOK_BUCKET.")
    upload.add_argument("--force", action="store_true", help="Overwrite immutable versioned S3 objects.")
    upload.add_argument("--create-bucket", action="store_true", help="Create the S3 bucket if it does not exist.")

    generate_upload = subparsers.add_parser(
        "generate-and-upload", help="Generate a local rulebook and upload it to S3."
    )
    generate_upload.add_argument("--source", required=True, help="Path to local source rule file.")
    generate_upload.add_argument("--bucket", help="S3 bucket name. Defaults to RULEBOOK_BUCKET.")
    generate_upload.add_argument("--version", help="Immutable rulebook version.")
    generate_upload.add_argument(
        "--mode",
        choices=["auto", "llm", "deterministic"],
        help="Rule extraction mode. Defaults to RULEBOOK_GENERATION_MODE or auto.",
    )
    generate_upload.add_argument("--force", action="store_true", help="Overwrite immutable versioned S3 objects.")
    generate_upload.add_argument(
        "--create-bucket", action="store_true", help="Create the S3 bucket if it does not exist."
    )

    return parser


def _print_json(data: dict) -> None:
    print(json.dumps(data, indent=2, sort_keys=True))


def run(argv: list[str] | None = None) -> int:
    load_dotenv()
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "generate":
            version = args.version or VersionService.generate_version()
            result = RulebookGenerator(generation_mode=args.mode).generate(source_path=Path(args.source), version=version)
            _print_json(
                {
                    "status": "generated",
                    "version": result.version,
                    "rulebook_path": str(result.rulebook_path),
                    "metadata_path": str(result.metadata_path),
                    "rule_count": result.metadata.rule_count,
                }
            )
            return 0

        if args.command == "upload":
            result = S3Uploader(bucket=args.bucket).upload_version(
                version=args.version, force=args.force, create_bucket=args.create_bucket
            )
            _print_json(
                {
                    "status": "uploaded",
                    "version": args.version,
                    "bucket": result.bucket,
                    "uploaded_keys": result.uploaded_keys,
                }
            )
            return 0

        if args.command == "generate-and-upload":
            version = args.version or VersionService.generate_version()
            generated = RulebookGenerator(generation_mode=args.mode).generate(source_path=Path(args.source), version=version)
            uploaded = S3Uploader(bucket=args.bucket).upload_version(
                version=version, force=args.force, create_bucket=args.create_bucket
            )
            _print_json(
                {
                    "status": "generated-and-uploaded",
                    "version": version,
                    "bucket": uploaded.bucket,
                    "rulebook_path": str(generated.rulebook_path),
                    "metadata_path": str(generated.metadata_path),
                    "uploaded_keys": uploaded.uploaded_keys,
                }
            )
            return 0

        parser.error(f"Unsupported command: {args.command}")
        return 2
    except (FileNotFoundError, ValueError, RuntimeError, ValidationError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(run())
