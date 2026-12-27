from __future__ import annotations

import re
from dataclasses import dataclass

from app.document_processing.pdf_processor import ExtractedPage


@dataclass
class DocumentChunk:
    id: str
    document_id: str
    page_number: int
    chunk_index: int
    section_heading: str
    text: str
    char_start: int
    char_end: int
    token_estimate: int


HEADING_PATTERN = re.compile(
    r"^(?:"
    r"SEMESTER\s*[:\-–]?\s*[IVX0-9]+|"
    r"UNIT\s*[:\-–]?\s*[IVX0-9]+|"
    r"COURSE\s+OUTCOMES?|"
    r"OBJECTIVES?|"
    r"TEXT\s*BOOKS?|"
    r"REFERENCE\s*BOOKS?|"
    r"LIST\s+OF\s+EXPERIMENTS?|"
    r"PROFESSIONAL\s+ELECTIVE|"
    r"OPEN\s+ELECTIVE|"
    r"PROGRAM(?:ME)?\s+(?:OUTCOMES?|EDUCATIONAL\s+OBJECTIVES?|SPECIFIC\s+OUTCOMES?)|"
    r"VISION|MISSION|REGULATIONS|"
    r"[A-Z0-9]{2,4}[0-9]{2,4}[A-Z]?\s+[A-Z][A-Za-z0-9 &,\-/()]{3,}"
    r")",
    re.IGNORECASE,
)


def detect_heading(line: str) -> bool:
    stripped = line.strip()
    if len(stripped) < 4 or len(stripped) > 100:
        return False
    if HEADING_PATTERN.match(stripped):
        return True
    alpha = [c for c in stripped if c.isalpha()]
    if len(alpha) >= 6 and sum(1 for c in alpha if c.isupper()) / len(alpha) >= 0.85:
        return True
    return False


def chunk_pages(
    document_id: str,
    pages: list[ExtractedPage],
    chunk_size: int = 750,
    chunk_overlap: int = 120,
) -> list[DocumentChunk]:
    """
    Page-preserving, paragraph- & heading-aware chunker.
    Each chunk strictly belongs to a single 1-based PDF page so citations remain exact.
    """
    if chunk_size < 150:
        raise ValueError("chunk_size must be at least 150 characters.")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size // 2:
        raise ValueError("chunk_overlap must be >= 0 and less than half of chunk_size.")

    chunks: list[DocumentChunk] = []
    global_idx = 0
    active_heading = "General"

    for page in pages:
        text = page.text.strip()
        if not text:
            continue

        # Update heading from lines on this page
        lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
        for ln in lines[:6]:
            if detect_heading(ln) and "Approved by" not in ln and "| P a g e" not in ln:
                active_heading = ln[:90]
                break

        # Build paragraph units with approximate char offsets
        paragraphs: list[tuple[int, int, str]] = []
        cursor = 0
        for raw_para in re.split(r"\n{2,}", text):
            p = raw_para.strip()
            if not p:
                continue
            pos = text.find(p, cursor)
            if pos == -1:
                pos = cursor
            end = pos + len(p)
            cursor = end
            paragraphs.append((pos, end, p))

        if not paragraphs:
            paragraphs = [(0, len(text), text)]

        # Merge paragraphs up to chunk_size with overlap
        current_text = ""
        current_start = 0
        current_end = 0
        page_heading = active_heading

        def flush_chunk(c_text: str, c_start: int, c_end: int) -> None:
            nonlocal global_idx
            cleaned = c_text.strip()
            if len(cleaned) < 25:
                return
            cid = f"{document_id}_p{page.page_number}_c{global_idx}"
            chunks.append(
                DocumentChunk(
                    id=cid,
                    document_id=document_id,
                    page_number=page.page_number,
                    chunk_index=global_idx,
                    section_heading=page_heading,
                    text=cleaned,
                    char_start=c_start,
                    char_end=c_end,
                    token_estimate=max(1, len(cleaned) // 4),
                )
            )
            global_idx += 1

        for p_start, p_end, p_text in paragraphs:
            first_line = p_text.split("\n")[0].strip()
            if detect_heading(first_line) and "Approved by" not in first_line:
                page_heading = first_line[:90]
                active_heading = page_heading

            if len(p_text) > chunk_size:
                # Flush existing buffer first
                if current_text:
                    flush_chunk(current_text, current_start, current_end)
                    current_text = ""
                # Split long paragraph cleanly on sentence/whitespace boundaries
                step = max(100, chunk_size - chunk_overlap)
                pos = 0
                while pos < len(p_text):
                    slice_end = min(len(p_text), pos + chunk_size)
                    if slice_end < len(p_text):
                        # Try to snap to a sentence or space boundary
                        snap = max(
                            p_text.rfind(". ", pos + chunk_size // 2, slice_end),
                            p_text.rfind("\n", pos + chunk_size // 2, slice_end),
                            p_text.rfind(" ", pos + chunk_size // 2, slice_end),
                        )
                        if snap > pos:
                            slice_end = snap + 1
                    sub = p_text[pos:slice_end]
                    flush_chunk(sub, p_start + pos, p_start + slice_end)
                    if slice_end >= len(p_text):
                        break
                    pos = max(pos + 1, slice_end - chunk_overlap)
                continue

            if not current_text:
                current_text = p_text
                current_start = p_start
                current_end = p_end
            elif len(current_text) + 2 + len(p_text) <= chunk_size:
                current_text += "\n\n" + p_text
                current_end = p_end
            else:
                flush_chunk(current_text, current_start, current_end)
                if chunk_overlap > 0:
                    overlap_tail = current_text[-chunk_overlap:].lstrip()
                    current_text = overlap_tail + "\n\n" + p_text
                    current_start = max(0, current_end - len(overlap_tail))
                else:
                    current_text = p_text
                    current_start = p_start
                current_end = p_end

        if current_text:
            flush_chunk(current_text, current_start, current_end)

    return chunks
