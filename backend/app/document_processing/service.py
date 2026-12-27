from __future__ import annotations

import shutil
import uuid
from pathlib import Path
from typing import Any

from app.core.config import DEFAULT_RAG_CONFIG, UPLOADS_DIR, ensure_dirs
from app.core.database import get_db, log_event, utc_now_iso
from app.document_processing.chunker import chunk_pages
from app.document_processing.pdf_processor import ExtractedPage, extract_pdf, sanitize_filename
from app.retrieval.vector_store import build_document_index, delete_document_index


def ingest_pdf_file(
    source_path: Path,
    title_override: str | None = None,
    source_url: str | None = None,
    publication_info: str | None = None,
    license_info: str | None = None,
    retrieval_date: str | None = None,
    chunk_size: int = DEFAULT_RAG_CONFIG["chunk_size"],
    chunk_overlap: int = DEFAULT_RAG_CONFIG["chunk_overlap"],
    copy_to_uploads: bool = False,
) -> dict[str, Any]:
    ensure_dirs()
    extracted = extract_pdf(source_path, title_override=title_override)

    # Duplicate check by SHA-256
    with get_db() as conn:
        existing = conn.execute("SELECT id, title, page_count, chunk_count FROM documents WHERE sha256 = ?", (extracted.sha256,)).fetchone()
        if existing:
            return {
                "duplicate": True,
                "document": dict(existing),
                "message": "Document with identical SHA-256 hash already exists in library.",
            }

    doc_id = f"doc_{uuid.uuid4().hex[:10]}"
    final_path = source_path
    if copy_to_uploads:
        safe_name = f"{doc_id}_{sanitize_filename(source_path.name)}"
        final_path = UPLOADS_DIR / safe_name
        shutil.copy2(source_path, final_path)

    chunks = chunk_pages(
        document_id=doc_id,
        pages=extracted.pages,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )

    now = utc_now_iso()
    status = "needs_ocr" if extracted.needs_ocr else "ready"
    chunk_dicts = [
        {
            "id": c.id,
            "document_id": c.document_id,
            "page_number": c.page_number,
            "chunk_index": c.chunk_index,
            "section_heading": c.section_heading,
            "text": c.text,
            "char_start": c.char_start,
            "char_end": c.char_end,
            "token_estimate": c.token_estimate,
        }
        for c in chunks
    ]

    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO documents (
                id, title, filename, file_path, sha256, file_size_bytes,
                page_count, non_empty_pages, chunk_count, source_url,
                publication_info, license_info, retrieval_date, status,
                needs_ocr, chunk_size, chunk_overlap, created_at, last_accessed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                doc_id, extracted.title, final_path.name, str(final_path),
                extracted.sha256, extracted.file_size_bytes,
                extracted.page_count, extracted.non_empty_pages, len(chunks),
                source_url, publication_info, license_info, retrieval_date,
                status, 1 if extracted.needs_ocr else 0,
                chunk_size, chunk_overlap, now, now,
            ),
        )
        conn.executemany(
            "INSERT INTO pages (document_id, page_number, text, char_count, extraction_status) VALUES (?, ?, ?, ?, ?)",
            [(doc_id, p.page_number, p.text, p.char_count, p.extraction_status) for p in extracted.pages],
        )
        conn.executemany(
            """
            INSERT INTO chunks (
                id, document_id, page_number, chunk_index, section_heading,
                text, char_start, char_end, token_estimate
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    c["id"], c["document_id"], c["page_number"], c["chunk_index"],
                    c["section_heading"], c["text"], c["char_start"],
                    c["char_end"], c["token_estimate"],
                )
                for c in chunk_dicts
            ],
        )

    index_info = None
    if chunk_dicts and not extracted.needs_ocr:
        index_info = build_document_index(doc_id, chunk_dicts)

    log_event(
        "INFO",
        "ingestion",
        f"Ingested '{extracted.title}' ({extracted.page_count} pages, {len(chunks)} chunks)",
        {"document_id": doc_id, "sha256": extracted.sha256[:16]},
    )

    return {
        "duplicate": False,
        "document": {
            "id": doc_id,
            "title": extracted.title,
            "filename": final_path.name,
            "page_count": extracted.page_count,
            "non_empty_pages": extracted.non_empty_pages,
            "chunk_count": len(chunks),
            "needs_ocr": extracted.needs_ocr,
            "status": status,
            "sha256": extracted.sha256,
        },
        "index": index_info,
    }


def reindex_document(document_id: str, chunk_size: int, chunk_overlap: int) -> dict[str, Any]:
    with get_db() as conn:
        page_rows = conn.execute(
            "SELECT page_number, text, char_count, extraction_status FROM pages WHERE document_id = ? ORDER BY page_number ASC",
            (document_id,),
        ).fetchall()
        if not page_rows:
            raise FileNotFoundError(f"No pages found for document {document_id}")

        pages = [
            ExtractedPage(
                page_number=r["page_number"],
                text=r["text"],
                char_count=r["char_count"],
                extraction_status=r["extraction_status"],
            )
            for r in page_rows
        ]
        chunks = chunk_pages(document_id, pages, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        chunk_dicts = [
            {
                "id": c.id,
                "document_id": c.document_id,
                "page_number": c.page_number,
                "chunk_index": c.chunk_index,
                "section_heading": c.section_heading,
                "text": c.text,
                "char_start": c.char_start,
                "char_end": c.char_end,
                "token_estimate": c.token_estimate,
            }
            for c in chunks
        ]
        conn.execute("DELETE FROM chunks WHERE document_id = ?", (document_id,))
        conn.executemany(
            """
            INSERT INTO chunks (
                id, document_id, page_number, chunk_index, section_heading,
                text, char_start, char_end, token_estimate
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    c["id"], c["document_id"], c["page_number"], c["chunk_index"],
                    c["section_heading"], c["text"], c["char_start"],
                    c["char_end"], c["token_estimate"],
                )
                for c in chunk_dicts
            ],
        )
        conn.execute(
            "UPDATE documents SET chunk_count = ?, chunk_size = ?, chunk_overlap = ?, last_accessed_at = ? WHERE id = ?",
            (len(chunk_dicts), chunk_size, chunk_overlap, utc_now_iso(), document_id),
        )

    index_info = build_document_index(document_id, chunk_dicts)
    log_event("INFO", "ingestion", f"Re-indexed {document_id} with chunk_size={chunk_size}, overlap={chunk_overlap} ({len(chunk_dicts)} chunks)")
    return index_info


def remove_document(document_id: str) -> bool:
    with get_db() as conn:
        row = conn.execute("SELECT id, file_path FROM documents WHERE id = ?", (document_id,)).fetchone()
        if not row:
            return False
        conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
    delete_document_index(document_id)
    fp = Path(row["file_path"])
    if fp.exists() and UPLOADS_DIR in fp.parents:
        fp.unlink(missing_ok=True)
    log_event("INFO", "ingestion", f"Deleted document {document_id}")
    return True
