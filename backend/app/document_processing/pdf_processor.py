from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf


@dataclass
class ExtractedPage:
    page_number: int  # 1-based human-readable PDF page number
    text: str
    char_count: int
    extraction_status: str  # "ok", "sparse", "empty"


@dataclass
class ExtractedDocument:
    title: str
    filename: str
    file_path: str
    sha256: str
    file_size_bytes: int
    page_count: int
    non_empty_pages: int
    needs_ocr: bool
    pages: list[ExtractedPage]


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sanitize_filename(name: str) -> str:
    cleaned = Path(name).name
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "_", cleaned).strip("._")
    if not cleaned.lower().endswith(".pdf"):
        cleaned += ".pdf"
    return cleaned[:120] or "document.pdf"


def clean_page_text(raw: str) -> str:
    # Normalize spaced-out PDF header artifacts while preserving paragraph breaks and line structure
    text = raw.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pdf(file_path: Path, title_override: str | None = None) -> ExtractedDocument:
    if not file_path.exists():
        raise FileNotFoundError(f"PDF file not found: {file_path}")
    file_size = file_path.stat().st_size
    if file_size == 0:
        raise ValueError("Uploaded PDF file is empty (0 bytes).")

    sha = compute_sha256(file_path)
    try:
        doc = pymupdf.open(str(file_path))
    except Exception as exc:
        raise ValueError(f"Invalid or corrupt PDF file: {exc}") from exc

    try:
        page_count = len(doc)
        if page_count == 0:
            raise ValueError("PDF contains 0 pages.")

        meta = doc.metadata or {}
        raw_title = title_override or (meta.get("title") or "").strip() or file_path.stem.replace("_", " ")

        pages: list[ExtractedPage] = []
        non_empty = 0
        for idx in range(page_count):
            raw_text = doc[idx].get_text("text") or ""
            cleaned = clean_page_text(raw_text)
            char_len = len(cleaned)
            if char_len >= 40:
                status = "ok"
                non_empty += 1
            elif char_len > 0:
                status = "sparse"
                non_empty += 1
            else:
                status = "empty"
            pages.append(
                ExtractedPage(
                    page_number=idx + 1,
                    text=cleaned,
                    char_count=char_len,
                    extraction_status=status,
                )
            )

        needs_ocr = (non_empty / max(1, page_count)) < 0.5
        return ExtractedDocument(
            title=raw_title[:200],
            filename=file_path.name,
            file_path=str(file_path),
            sha256=sha,
            file_size_bytes=file_size,
            page_count=page_count,
            non_empty_pages=non_empty,
            needs_ocr=needs_ocr,
            pages=pages,
        )
    finally:
        doc.close()


def render_page_png(file_path: Path, page_number: int, dpi: int = 120) -> bytes:
    """Render a single 1-based PDF page to PNG bytes for the in-app PDF viewer."""
    doc = pymupdf.open(str(file_path))
    try:
        if page_number < 1 or page_number > len(doc):
            raise IndexError(f"Page {page_number} out of range (1..{len(doc)})")
        page = doc[page_number - 1]
        zoom = dpi / 72.0
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        return pix.tobytes("png")
    finally:
        doc.close()
