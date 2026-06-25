from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import boto3
from botocore.exceptions import ClientError, BotoCoreError
from boto3.exceptions import S3UploadFailedError

from app.services.version_service import VersionService


RULEBOOK_FILE = "rulebook.json"
METADATA_FILE = "metadata.json"


@dataclass(frozen=True)
class S3UploadResult:
    bucket: str
    uploaded_keys: list[str]


def get_rulebook_s3_key(version: str | None = None) -> str:
    if version:
        return f"rulebooks/{version}/rulebook.json"
    return "rulebooks/latest/rulebook.json"


def get_metadata_s3_key(version: str | None = None) -> str:
    if version:
        return f"rulebooks/{version}/metadata.json"
    return "rulebooks/latest/metadata.json"


class S3Uploader:
    def __init__(
        self,
        bucket: str | None = None,
        output_dir: Path | None = None,
        region_name: str | None = None,
        s3_client=None,
    ) -> None:
        self.bucket = bucket or os.getenv("RULEBOOK_BUCKET")
        if not self.bucket:
            raise ValueError("S3 bucket is required. Pass --bucket or set RULEBOOK_BUCKET.")
        self.output_dir = output_dir or Path(os.getenv("LOCAL_RULEBOOK_OUTPUT_DIR", "./generated_rulebooks"))
        self.region_name = region_name or os.getenv("AWS_REGION", "us-east-1")
        self.s3_client = s3_client or boto3.client("s3", region_name=self.region_name)

    def upload_version(self, version: str, force: bool = False, create_bucket: bool = False) -> S3UploadResult:
        VersionService.validate_version(version)
        version_dir = self.output_dir / version
        rulebook_path = version_dir / RULEBOOK_FILE
        metadata_path = version_dir / METADATA_FILE

        for path in (rulebook_path, metadata_path):
            if not path.exists():
                raise FileNotFoundError(f"Generated file does not exist: {path}")

        versioned_keys = [get_rulebook_s3_key(version), get_metadata_s3_key(version)]
        latest_keys = [get_rulebook_s3_key(), get_metadata_s3_key()]

        try:
            if create_bucket:
                self.ensure_bucket_exists()

            if not force:
                for key in versioned_keys:
                    if self._object_exists(key):
                        raise RuntimeError(
                            f"Refusing to overwrite immutable S3 object s3://{self.bucket}/{key}. "
                            "Re-run with --force to overwrite."
                        )

            self._upload_file(rulebook_path, versioned_keys[0])
            self._upload_file(metadata_path, versioned_keys[1])
            self._upload_file(rulebook_path, latest_keys[0])
            self._upload_file(metadata_path, latest_keys[1])
        except (BotoCoreError, ClientError, S3UploadFailedError) as exc:
            raise RuntimeError(f"S3 upload failed: {exc}") from exc

        return S3UploadResult(bucket=self.bucket, uploaded_keys=versioned_keys + latest_keys)

    def ensure_bucket_exists(self) -> None:
        try:
            self.s3_client.head_bucket(Bucket=self.bucket)
            return
        except ClientError as exc:
            status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
            error_code = exc.response.get("Error", {}).get("Code")
            if status not in {404, 301} and error_code not in {"404", "NoSuchBucket", "NotFound"}:
                raise

        create_kwargs = {"Bucket": self.bucket}
        if self.region_name != "us-east-1":
            create_kwargs["CreateBucketConfiguration"] = {"LocationConstraint": self.region_name}
        self.s3_client.create_bucket(**create_kwargs)

        waiter = getattr(self.s3_client, "get_waiter", None)
        if waiter:
            waiter("bucket_exists").wait(Bucket=self.bucket)

    def _object_exists(self, key: str) -> bool:
        try:
            self.s3_client.head_object(Bucket=self.bucket, Key=key)
            return True
        except ClientError as exc:
            status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
            error_code = exc.response.get("Error", {}).get("Code")
            if status == 404 or error_code in {"404", "NoSuchKey", "NotFound"}:
                return False
            raise

    def _upload_file(self, path: Path, key: str) -> None:
        self.s3_client.upload_file(
            Filename=str(path),
            Bucket=self.bucket,
            Key=key,
            ExtraArgs={"ContentType": "application/json"},
        )
