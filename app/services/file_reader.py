from __future__ import annotations

from pathlib import Path

from docx import Document


SUPPORTED_TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".json", ".yaml", ".yml", ".html", ".rtf"}
SUPPORTED_BINARY_EXTENSIONS = {".docx"}
SUPPORTED_EXTENSIONS = SUPPORTED_TEXT_EXTENSIONS | SUPPORTED_BINARY_EXTENSIONS


class RuleFileReader:
    def read(self, source_path: Path) -> str:
        if not source_path.exists():
            raise FileNotFoundError(f"Source file does not exist: {source_path}")
        if not source_path.is_file():
            raise ValueError(f"Source path is not a file: {source_path}")

        suffix = source_path.suffix.lower()
        if suffix == ".docx":
            return self._read_docx(source_path)

        if suffix in SUPPORTED_TEXT_EXTENSIONS or not suffix:
            return self._read_text(source_path)

        try:
            return self._read_text(source_path)
        except UnicodeDecodeError as exc:
            supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
            raise ValueError(
                f"Unsupported or non-text source file type '{suffix}'. Supported types include: {supported}"
            ) from exc

    @staticmethod
    def _read_docx(source_path: Path) -> str:
        document = Document(source_path)
        paragraphs = [paragraph.text.strip() for paragraph in document.paragraphs if paragraph.text.strip()]
        return "\n".join(paragraphs)

    @staticmethod
    def _read_text(source_path: Path) -> str:
        try:
            return source_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return source_path.read_text(encoding="latin-1")
