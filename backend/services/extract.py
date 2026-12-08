"""Text extraction from PDF, DOCX, and plain text files."""

from __future__ import annotations

from pathlib import Path
from typing import Final


class ExtractionError(Exception):
    """Raised when text extraction fails."""
    pass


# Supported file extensions
SUPPORTED_EXTENSIONS: Final[set[str]] = {".pdf", ".docx", ".txt", ".md"}


def extract_text_from_pdf(file_path: Path) -> str:
    """Extract text from a PDF file using pdfplumber."""
    import pdfplumber

    text_parts = []
    try:
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
    except Exception as e:
        raise ExtractionError(f"Failed to extract text from PDF: {e}") from e

    return "\n\n".join(text_parts)


def extract_text_from_docx(file_path: Path) -> str:
    """Extract text from a DOCX file using python-docx."""
    from docx import Document

    try:
        doc = Document(file_path)
        text_parts = []
        for paragraph in doc.paragraphs:
            if paragraph.text.strip():
                text_parts.append(paragraph.text)
        # Also extract from tables
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text for cell in row.cells)
                if row_text.strip():
                    text_parts.append(row_text)
    except Exception as e:
        raise ExtractionError(f"Failed to extract text from DOCX: {e}") from e

    return "\n\n".join(text_parts)


def extract_text_from_txt(file_path: Path) -> str:
    """Extract text from a plain text file."""
    try:
        return file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        # Try latin-1 as fallback
        return file_path.read_text(encoding="latin-1")
    except Exception as e:
        raise ExtractionError(f"Failed to read text file: {e}") from e


def extract_text(file_path: Path) -> str:
    """
    Extract text from a file based on its extension.

    Args:
        file_path: Path to the file

    Returns:
        Extracted text content

    Raises:
        ExtractionError: If file type is unsupported or extraction fails
    """
    suffix = file_path.suffix.lower()

    if suffix not in SUPPORTED_EXTENSIONS:
        raise ExtractionError(
            f"Unsupported file type: {suffix}. Supported: {', '.join(SUPPORTED_EXTENSIONS)}"
        )

    if suffix == ".pdf":
        return extract_text_from_pdf(file_path)
    elif suffix == ".docx":
        return extract_text_from_docx(file_path)
    else:  # .txt, .md
        return extract_text_from_txt(file_path)


def validate_file_size(file_path: Path, max_size_mb: int = 10) -> None:
    """Validate file size is within limits."""
    size_mb = file_path.stat().st_size / (1024 * 1024)
    if size_mb > max_size_mb:
        raise ExtractionError(f"File too large: {size_mb:.1f}MB (max {max_size_mb}MB)")