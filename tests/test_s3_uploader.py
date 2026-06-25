from pathlib import Path

from botocore.exceptions import ClientError

from app.services.s3_uploader import S3Uploader, get_metadata_s3_key, get_rulebook_s3_key


class FakeS3Client:
    def __init__(self, existing_keys: set[str] | None = None, bucket_exists: bool = True) -> None:
        self.existing_keys = existing_keys or set()
        self.bucket_exists = bucket_exists
        self.created_buckets: list[dict] = []
        self.uploads: list[tuple[str, str, str]] = []

    def head_bucket(self, Bucket: str) -> dict:
        if self.bucket_exists:
            return {}
        raise ClientError(
            {"Error": {"Code": "404"}, "ResponseMetadata": {"HTTPStatusCode": 404}},
            "HeadBucket",
        )

    def create_bucket(self, **kwargs) -> dict:
        self.created_buckets.append(kwargs)
        self.bucket_exists = True
        return {}

    def get_waiter(self, name: str):
        class FakeWaiter:
            def wait(self, Bucket: str) -> None:
                return None

        return FakeWaiter()

    def head_object(self, Bucket: str, Key: str) -> dict:
        if Key in self.existing_keys:
            return {}
        raise ClientError(
            {"Error": {"Code": "404"}, "ResponseMetadata": {"HTTPStatusCode": 404}},
            "HeadObject",
        )

    def upload_file(self, Filename: str, Bucket: str, Key: str, ExtraArgs: dict) -> None:
        self.uploads.append((Filename, Bucket, Key))
        self.existing_keys.add(Key)


def test_s3_key_generation() -> None:
    assert get_rulebook_s3_key() == "rulebooks/latest/rulebook.json"
    assert get_rulebook_s3_key("2026.06.25-001") == "rulebooks/2026.06.25-001/rulebook.json"
    assert get_metadata_s3_key() == "rulebooks/latest/metadata.json"
    assert get_metadata_s3_key("2026.06.25-001") == "rulebooks/2026.06.25-001/metadata.json"


def test_upload_version_uploads_versioned_and_latest_keys(tmp_path: Path) -> None:
    version_dir = tmp_path / "2026.06.25-001"
    version_dir.mkdir()
    (version_dir / "rulebook.json").write_text("{}", encoding="utf-8")
    (version_dir / "metadata.json").write_text("{}", encoding="utf-8")
    fake_s3 = FakeS3Client()

    result = S3Uploader(bucket="bucket", output_dir=tmp_path, s3_client=fake_s3).upload_version(
        version="2026.06.25-001"
    )

    assert result.uploaded_keys == [
        "rulebooks/2026.06.25-001/rulebook.json",
        "rulebooks/2026.06.25-001/metadata.json",
        "rulebooks/latest/rulebook.json",
        "rulebooks/latest/metadata.json",
    ]
    assert [upload[2] for upload in fake_s3.uploads] == result.uploaded_keys


def test_upload_version_refuses_existing_immutable_key_without_force(tmp_path: Path) -> None:
    version_dir = tmp_path / "2026.06.25-001"
    version_dir.mkdir()
    (version_dir / "rulebook.json").write_text("{}", encoding="utf-8")
    (version_dir / "metadata.json").write_text("{}", encoding="utf-8")
    fake_s3 = FakeS3Client(existing_keys={"rulebooks/2026.06.25-001/rulebook.json"})

    try:
        S3Uploader(bucket="bucket", output_dir=tmp_path, s3_client=fake_s3).upload_version(
            version="2026.06.25-001"
        )
    except RuntimeError as exc:
        assert "Refusing to overwrite immutable S3 object" in str(exc)
    else:
        raise AssertionError("Expected immutable overwrite to raise RuntimeError")


def test_upload_version_can_create_missing_bucket(tmp_path: Path) -> None:
    version_dir = tmp_path / "2026.06.25-001"
    version_dir.mkdir()
    (version_dir / "rulebook.json").write_text("{}", encoding="utf-8")
    (version_dir / "metadata.json").write_text("{}", encoding="utf-8")
    fake_s3 = FakeS3Client(bucket_exists=False)

    S3Uploader(bucket="knight-rulebooks", output_dir=tmp_path, s3_client=fake_s3).upload_version(
        version="2026.06.25-001",
        create_bucket=True,
    )

    assert fake_s3.created_buckets == [{"Bucket": "knight-rulebooks"}]
    assert len(fake_s3.uploads) == 4


def test_create_bucket_uses_location_constraint_outside_us_east_1() -> None:
    fake_s3 = FakeS3Client(bucket_exists=False)

    S3Uploader(
        bucket="knight-rulebooks",
        output_dir=Path("/tmp"),
        region_name="us-west-2",
        s3_client=fake_s3,
    ).ensure_bucket_exists()

    assert fake_s3.created_buckets == [
        {"Bucket": "knight-rulebooks", "CreateBucketConfiguration": {"LocationConstraint": "us-west-2"}}
    ]
