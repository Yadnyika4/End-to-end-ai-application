"""
pdf_utils.py
------------
Helpers for saving uploaded PDF files temporarily and extracting their text
content using PyPDF2.
"""

import os
import uuid
from dataclasses import dataclass

from PyPDF2 import PdfReader
from fastapi import UploadFile

from config import settings, logger


class PDFProcessingError(Exception):
    """Raised when a PDF cannot be read or text cannot be extracted."""


@dataclass
class PDFExtractionResult:
    """Result of extracting text from a PDF file."""

    filename: str
    text: str
    num_pages: int
    num_characters: int


class PDFProcessor:
    """Encapsulates PDF storage + text extraction logic."""

    def __init__(self, upload_dir: str = settings.upload_dir) -> None:
        self.upload_dir = upload_dir
        os.makedirs(self.upload_dir, exist_ok=True)

    def _validate_file(self, upload_file: UploadFile) -> None:
        """Validate file type before processing."""
        if not upload_file.filename.lower().endswith(".pdf"):
            raise PDFProcessingError("Only PDF files are supported.")

    async def save_temp_file(self, upload_file: UploadFile) -> str:
        """
        Persist an uploaded file to disk temporarily and return its path.
        A UUID prefix avoids collisions between concurrent sessions.
        """
        self._validate_file(upload_file)

        safe_name = f"{uuid.uuid4().hex}_{upload_file.filename}"
        dest_path = os.path.join(self.upload_dir, safe_name)

        contents = await upload_file.read()

        max_bytes = settings.max_upload_mb * 1024 * 1024
        if len(contents) > max_bytes:
            raise PDFProcessingError(
                f"File exceeds the maximum allowed size of {settings.max_upload_mb} MB."
            )
        if len(contents) == 0:
            raise PDFProcessingError("Uploaded file is empty.")

        with open(dest_path, "wb") as f:
            f.write(contents)

        logger.info("Saved uploaded PDF to %s (%d bytes)", dest_path, len(contents))
        return dest_path

    def extract_text(self, file_path: str, original_filename: str) -> PDFExtractionResult:
        """Extract all text from a PDF file at `file_path`."""
        try:
            reader = PdfReader(file_path)
        except Exception as exc:  # noqa: BLE001
            raise PDFProcessingError(f"Could not open PDF file: {exc}") from exc

        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:  # noqa: BLE001
                raise PDFProcessingError("PDF is encrypted and could not be decrypted.") from exc

        pages_text = []
        for page in reader.pages:
            try:
                pages_text.append(page.extract_text() or "")
            except Exception as exc:  # noqa: BLE001
                logger.warning("Failed to extract text from a page: %s", exc)
                pages_text.append("")

        full_text = "\n".join(pages_text).strip()

        if not full_text:
            raise PDFProcessingError(
                "No extractable text found in the PDF. It may be a scanned/image-only document."
            )

        return PDFExtractionResult(
            filename=original_filename,
            text=full_text,
            num_pages=len(reader.pages),
            num_characters=len(full_text),
        )

    def cleanup(self, file_path: str) -> None:
        """Remove a temporary file from disk, ignoring errors."""
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except OSError as exc:
            logger.warning("Failed to delete temp file %s: %s", file_path, exc)


pdf_processor = PDFProcessor()
