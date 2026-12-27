from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import faiss
import numpy as np

from app.core.config import FAISS_DIR, ensure_dirs
from app.core.database import get_db
from app.embeddings.embedder import embedder
from app.retrieval.query_analysis import (
    course_codes,
    evidence_coverage,
    is_semester_syllabus_query,
    phrase_match_score,
    query_terms,
    semester_heading_number,
    semester_number,
)


@dataclass
class RetrievedChunk:
    chunk_id: str
    document_id: str
    document_title: str
    page_number: int
    section_heading: str
    text: str
    dense_score: float
    lexical_score: float
    combined_score: float
    rank: int
    retrieval_mode: str


TOKEN_RE = re.compile(r"[a-zA-Z0-9]{2,}")


def _tokenize(text: str) -> list[str]:
    return [t.lower() for t in TOKEN_RE.findall(text)]


class BM25Index:
    """Lightweight dependency-free BM25 index for exact term/code matching in syllabi."""

    def __init__(self, docs: list[str], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.tokenized = [_tokenize(d) for d in docs]
        self.N = len(self.tokenized)
        self.doc_lens = [len(d) for d in self.tokenized]
        self.avgdl = sum(self.doc_lens) / max(1, self.N)
        self.df: dict[str, int] = Counter()
        self.tfs: list[Counter[str]] = []
        for tokens in self.tokenized:
            tf = Counter(tokens)
            self.tfs.append(tf)
            for term in tf:
                self.df[term] += 1

    def score_all(self, query: str) -> list[float]:
        q_tokens = _tokenize(query)
        scores = [0.0] * self.N
        if not q_tokens or self.N == 0:
            return scores
        for term in q_tokens:
            df = self.df.get(term, 0)
            if df == 0:
                continue
            idf = math.log(1.0 + (self.N - df + 0.5) / (df + 0.5))
            for i in range(self.N):
                tf = self.tfs[i].get(term, 0)
                if tf == 0:
                    continue
                denom = tf + self.k1 * (1.0 - self.b + self.b * (self.doc_lens[i] / max(1.0, self.avgdl)))
                scores[i] += idf * (tf * (self.k1 + 1.0)) / denom
        return scores


def _index_paths(document_id: str) -> tuple[Path, Path]:
    ensure_dirs()
    return FAISS_DIR / f"{document_id}.index", FAISS_DIR / f"{document_id}.meta.json"


def build_document_index(document_id: str, chunks: list[dict[str, Any]]) -> dict[str, Any]:
    if not chunks:
        raise ValueError("Cannot build index with 0 chunks.")
    texts = [c["text"] for c in chunks]
    vectors = embedder.embed_texts(texts, batch_size=32)
    dim = vectors.shape[1]

    index = faiss.IndexFlatIP(dim)
    index.add(vectors)

    idx_path, meta_path = _index_paths(document_id)
    faiss.write_index(index, str(idx_path))
    meta_records = [
        {
            "chunk_id": c["id"],
            "document_id": document_id,
            "page_number": c["page_number"],
            "section_heading": c.get("section_heading") or "General",
        }
        for c in chunks
    ]
    meta_path.write_text(json.dumps(meta_records), encoding="utf-8")
    return {"document_id": document_id, "vectors": len(chunks), "dimensions": dim, "index_path": str(idx_path)}


def delete_document_index(document_id: str) -> None:
    idx_path, meta_path = _index_paths(document_id)
    for p in (idx_path, meta_path):
        if p.exists():
            p.unlink()


def get_index_stats() -> dict[str, Any]:
    ensure_dirs()
    files = list(FAISS_DIR.glob("*.index"))
    total_bytes = sum(f.stat().st_size for f in files)
    return {
        "index_count": len(files),
        "total_size_mb": round(total_bytes / 1e6, 2),
        "index_dir": str(FAISS_DIR),
        "embedding_model": embedder.model_name,
        "embedding_loaded": embedder.is_loaded(),
    }


def retrieve(
    query: str,
    document_id: str,
    top_k: int = 4,
    mode: str = "dense",  # "dense" or "hybrid"
    page_filter: int | None = None,
) -> tuple[list[RetrievedChunk], dict[str, Any]]:
    idx_path, meta_path = _index_paths(document_id)
    if not idx_path.exists() or not meta_path.exists():
        raise FileNotFoundError(f"FAISS index missing for document {document_id}. Re-index document.")

    with get_db() as conn:
        doc_row = conn.execute("SELECT title FROM documents WHERE id = ?", (document_id,)).fetchone()
        doc_title = doc_row["title"] if doc_row else document_id
        rows = conn.execute(
            "SELECT id, chunk_index, page_number, section_heading, text FROM chunks WHERE document_id = ? ORDER BY chunk_index ASC",
            (document_id,),
        ).fetchall()

    chunk_map = {r["id"]: dict(r) for r in rows}
    meta_records: list[dict[str, Any]] = json.loads(meta_path.read_text(encoding="utf-8"))
    index = faiss.read_index(str(idx_path))

    q_vec = embedder.embed_query(query).reshape(1, -1)
    n_total = index.ntotal
    search_k = n_total
    dense_scores_arr, dense_idxs_arr = index.search(q_vec, search_k)

    dense_score_by_pos: dict[int, float] = {}
    for sc, pos in zip(dense_scores_arr[0].tolist(), dense_idxs_arr[0].tolist()):
        if pos >= 0:
            dense_score_by_pos[pos] = float(sc)

    # Compute BM25 lexical scores if hybrid mode
    bm25_scores: list[float] = [0.0] * len(meta_records)
    if mode == "hybrid":
        corpus = [
            f"{m.get('section_heading','')} {chunk_map.get(m['chunk_id'], {}).get('text', '')}"
            for m in meta_records
        ]
        bm25 = BM25Index(corpus)
        bm25_scores = bm25.score_all(query)

    # Filter candidates
    valid_positions = [
        i for i, m in enumerate(meta_records)
        if m["chunk_id"] in chunk_map and (page_filter is None or m["page_number"] == page_filter)
    ]

    if mode == "hybrid":
        # Reciprocal Rank Fusion (RRF) between dense & BM25 rankings
        dense_ranked = sorted(valid_positions, key=lambda i: dense_score_by_pos.get(i, -1.0), reverse=True)
        lex_ranked = sorted(valid_positions, key=lambda i: bm25_scores[i], reverse=True)
        dense_rank_map = {pos: r + 1 for r, pos in enumerate(dense_ranked)}
        lex_rank_map = {pos: r + 1 for r, pos in enumerate(lex_ranked)}

        max_bm25 = max((bm25_scores[i] for i in valid_positions), default=1.0) or 1.0
        query_identifiers = course_codes(query)
        focus_terms = query_terms(query)
        scored = []
        for i in valid_positions:
            d_sc = dense_score_by_pos.get(i, 0.0)
            l_sc = bm25_scores[i] / max_bm25
            rrf = (1.0 / (60.0 + dense_rank_map[i])) + (1.0 / (60.0 + lex_rank_map[i]))
            rank_fusion = min(1.0, rrf * 31.0)
            chunk_text = chunk_map[meta_records[i]["chunk_id"]]["text"]
            upper_text = chunk_text.upper()
            code_coverage = (
                sum(1 for code in query_identifiers if code in upper_text) / len(query_identifiers)
                if query_identifiers else 0.0
            )
            text_terms = {
                token.lower() for token in re.findall(r"[a-zA-Z0-9]+", chunk_text)
            }
            term_coverage = (
                len(focus_terms & text_terms) / len(focus_terms)
                if focus_terms else 0.0
            )
            phrase_score = phrase_match_score(query, chunk_text)
            combined = (
                0.30 * max(0.0, d_sc)
                + 0.20 * rank_fusion
                + 0.20 * l_sc
                + 0.20 * code_coverage
                + 0.10 * max(term_coverage, phrase_score)
            )
            scored.append((i, d_sc, l_sc, combined))
        scored.sort(key=lambda x: x[3], reverse=True)
    else:
        scored = [
            (i, dense_score_by_pos.get(i, -1.0), 0.0, dense_score_by_pos.get(i, -1.0))
            for i in valid_positions
        ]
        scored.sort(key=lambda x: x[3], reverse=True)

    selected = []
    seen_pages: set[int] = set()
    selected_positions: set[int] = set()
    requested_semester = (
        semester_number(query) if is_semester_syllabus_query(query) else None
    )
    semester_anchor_selected = False
    if requested_semester is not None:
        semester_anchors = [
            item for item in scored
            if semester_heading_number(
                chunk_map[meta_records[item[0]]["chunk_id"]]["text"]
            ) == requested_semester
        ]
        if semester_anchors:
            anchor = max(semester_anchors, key=lambda item: item[3])
            anchor_id = meta_records[anchor[0]]["chunk_id"]
            anchor_row = chunk_map[anchor_id]
            expected_chunk_index = anchor_row["chunk_index"]
            continuation = sorted(
                (
                    item for item in scored
                    if chunk_map[meta_records[item[0]]["chunk_id"]]["page_number"]
                    == anchor_row["page_number"]
                    and chunk_map[meta_records[item[0]]["chunk_id"]]["chunk_index"]
                    >= expected_chunk_index
                ),
                key=lambda item: chunk_map[
                    meta_records[item[0]]["chunk_id"]
                ]["chunk_index"],
            )
            for item in continuation:
                row = chunk_map[meta_records[item[0]]["chunk_id"]]
                if row["chunk_index"] != expected_chunk_index or len(selected) >= top_k:
                    break
                selected.append(item)
                selected_positions.add(item[0])
                expected_chunk_index += 1
            semester_anchor_selected = bool(selected)

    if mode == "hybrid" and not semester_anchor_selected:
        anchor_labels = course_codes(query)
        anchor_labels.extend(
            label.upper() for label in re.findall(r"\bCO\s*\d+\b", query, re.IGNORECASE)
        )
        for label in dict.fromkeys(anchor_labels):
            candidates = [
                item for item in scored
                if label in chunk_map[meta_records[item[0]]["chunk_id"]]["text"].upper()
            ]
            if candidates:
                best = max(candidates, key=lambda item: item[3])
                if best[0] not in selected_positions and len(selected) < top_k:
                    selected.append(best)
                    selected_positions.add(best[0])
                    seen_pages.add(meta_records[best[0]]["page_number"])

    if not semester_anchor_selected:
        for item in scored:
            if item[0] in selected_positions:
                continue
            page_number = meta_records[item[0]]["page_number"]
            if page_number not in seen_pages:
                selected.append(item)
                selected_positions.add(item[0])
                seen_pages.add(page_number)
            if len(selected) == top_k:
                break
    if len(selected) < top_k and not semester_anchor_selected:
        selected.extend(item for item in scored if item[0] not in selected_positions and len(selected) < top_k)

    results: list[RetrievedChunk] = []
    for rank, (pos, d_sc, l_sc, comb) in enumerate(selected, start=1):
        meta = meta_records[pos]
        ch = chunk_map[meta["chunk_id"]]
        results.append(
            RetrievedChunk(
                chunk_id=meta["chunk_id"],
                document_id=document_id,
                document_title=doc_title,
                page_number=ch["page_number"],
                section_heading=ch["section_heading"] or "General",
                text=ch["text"],
                dense_score=round(d_sc, 4),
                lexical_score=round(l_sc, 4),
                combined_score=round(comb, 4),
                rank=rank,
                retrieval_mode=mode,
            )
        )

    trace = {
        "query": query,
        "document_id": document_id,
        "mode": mode,
        "top_k": top_k,
        "total_chunks_searched": len(valid_positions),
        "top_dense_score": results[0].dense_score if results else 0.0,
        "top_combined_score": results[0].combined_score if results else 0.0,
        "pages_retrieved": [r.page_number for r in results],
        "query_term_coverage": round(
            evidence_coverage(query, [r.text for r in results])[0], 3
        ),
    }
    return results, trace
