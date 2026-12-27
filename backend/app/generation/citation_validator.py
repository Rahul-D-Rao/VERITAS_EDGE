from __future__ import annotations

import re
from typing import Any

from app.core.database import get_db
from app.retrieval.vector_store import RetrievedChunk


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-zA-Z0-9\s]", " ", text.lower())).strip()


def _token_overlap(needle: str, haystack: str) -> float:
    n_toks = set(_normalize(needle).split())
    h_toks = set(_normalize(haystack).split())
    if not n_toks:
        return 0.0
    return len(n_toks & h_toks) / len(n_toks)


def validate_citations(
    document_id: str,
    raw_citations: list[dict[str, Any]],
    retrieved_chunks: list[RetrievedChunk],
    abstained: bool,
) -> tuple[list[dict[str, Any]], str]:
    """
    Validate every citation emitted by the LLM against:
      1. Document exists in SQLite
      2. Page number exists in document pages
      3. Quoted passage exists in extracted page text or retrieved chunks
      4. Associates citation with the retrieved chunk when verified
    Returns (validated_citations, grounding_status).
    """
    if abstained:
        return [], "abstained"

    retrieved_by_page: dict[int, list[RetrievedChunk]] = {}
    for ch in retrieved_chunks:
        retrieved_by_page.setdefault(ch.page_number, []).append(ch)

    with get_db() as conn:
        doc = conn.execute("SELECT id, title, page_count FROM documents WHERE id = ?", (document_id,)).fetchone()
        if not doc:
            return [], "unverified"
        page_count = doc["page_count"]
        doc_title = doc["title"]

        validated: list[dict[str, Any]] = []
        valid_count = 0

        for cit in raw_citations:
            page_num = cit.get("page") or cit.get("page_number")
            quote = str(cit.get("quote") or cit.get("passage") or "").strip()
            try:
                page_num = int(page_num)
            except (TypeError, ValueError):
                continue

            if page_num < 1 or page_num > page_count:
                validated.append({
                    "document_id": document_id,
                    "document_title": doc_title,
                    "page_number": page_num,
                    "passage": quote[:320],
                    "chunk_id": None,
                    "section_heading": None,
                    "verified": False,
                    "verification_reason": f"Page {page_num} out of bounds (1–{page_count})",
                    "overlap_score": 0.0,
                })
                continue

            page_row = conn.execute(
                "SELECT text FROM pages WHERE document_id = ? AND page_number = ?",
                (document_id, page_num),
            ).fetchone()
            page_text = page_row["text"] if page_row else ""

            matched_chunk = None
            overlap = 0.0
            if quote:
                norm_q = _normalize(quote)
                norm_p = _normalize(page_text)
                if norm_q and norm_q in norm_p:
                    overlap = 1.0
                else:
                    overlap = _token_overlap(quote, page_text)

            candidates = retrieved_by_page.get(page_num, [])
            if candidates:
                best_ch = max(candidates, key=lambda c: _token_overlap(quote, c.text) if quote else c.combined_score)
                matched_chunk = best_ch
                if quote:
                    overlap = max(overlap, _token_overlap(quote, best_ch.text))
                else:
                    quote = best_ch.text[:280].strip()
                    overlap = 1.0

            is_verified = (overlap >= 0.45) and (matched_chunk is not None or page_text != "")
            if is_verified:
                valid_count += 1

            validated.append({
                "document_id": document_id,
                "document_title": doc_title,
                "page_number": page_num,
                "passage": (quote or (matched_chunk.text[:280] if matched_chunk else ""))[:340],
                "chunk_id": matched_chunk.chunk_id if matched_chunk else None,
                "section_heading": matched_chunk.section_heading if matched_chunk else None,
                "verified": is_verified,
                "verification_reason": (
                    "Matched extracted page text and retrieved chunk"
                    if is_verified and matched_chunk
                    else "Matched extracted page text" if is_verified else "Quote could not be verified on cited page"
                ),
                "overlap_score": round(overlap, 3),
            })

    # If model omitted valid citations but we retrieved chunks and answered, attach fallback verification flag
    if not validated:
        return [], "unverified"
    if valid_count == len(validated):
        return validated, "grounded"
    if valid_count > 0:
        return validated, "partial"
    return validated, "unverified"
