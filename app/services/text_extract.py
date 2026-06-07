"""Extract plain text from resume files before LLM parsing."""

from __future__ import annotations

import io
from pathlib import Path


def extract_text_from_bytes(content: bytes, filename: str) -> str:
    name = filename.lower()

    if name.endswith(".txt"):
        return _decode_text(content)

    if name.endswith(".pdf"):
        return _extract_pdf(content)

    if name.endswith(".docx"):
        return _extract_docx(content)

    if name.endswith(".doc"):
        raise ValueError("Legacy .doc files are not supported — save as .docx or .txt")

    text = _decode_text(content)
    if _looks_binary(text):
        raise ValueError("Unsupported file type — upload .txt, .pdf, or .docx")
    return text


def extract_text_from_path(path: Path) -> str:
    return extract_text_from_bytes(path.read_bytes(), path.name)


def _decode_text(content: bytes) -> str:
    for encoding in ("utf-8", "utf-16", "latin-1"):
        try:
            return content.decode(encoding).strip()
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", errors="ignore").strip()


def _looks_binary(text: str) -> bool:
    if not text:
        return True
    sample = text[:500]
    bad = sum(1 for c in sample if ord(c) < 32 and c not in "\t\n\r")
    return bad / max(len(sample), 1) > 0.15 or sample.startswith("%PDF")


def _extract_pdf(content: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(content))
    pages = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    text = "\n".join(pages).strip()
    if not text:
        raise ValueError("PDF contained no extractable text (scanned image PDFs need OCR)")
    return text


def _extract_docx(content: bytes) -> str:
    from docx import Document

    doc = Document(io.BytesIO(content))
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    text = "\n".join(paragraphs).strip()
    if not text:
        raise ValueError("DOCX contained no readable text")
    return text
