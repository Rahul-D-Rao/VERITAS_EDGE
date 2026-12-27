from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Generator

from app.core.config import DB_PATH, ensure_dirs


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def init_db() -> None:
    ensure_dirs()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        conn.executescript(
            """
            PRAGMA journal_mode=WAL;
            PRAGMA foreign_keys=ON;

            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                filename TEXT NOT NULL,
                file_path TEXT NOT NULL,
                sha256 TEXT NOT NULL UNIQUE,
                file_size_bytes INTEGER NOT NULL,
                page_count INTEGER NOT NULL,
                non_empty_pages INTEGER NOT NULL,
                chunk_count INTEGER DEFAULT 0,
                source_url TEXT,
                publication_info TEXT,
                license_info TEXT,
                retrieval_date TEXT,
                status TEXT NOT NULL DEFAULT 'ready',
                needs_ocr INTEGER NOT NULL DEFAULT 0,
                chunk_size INTEGER,
                chunk_overlap INTEGER,
                created_at TEXT NOT NULL,
                last_accessed_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS pages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id TEXT NOT NULL,
                page_number INTEGER NOT NULL,
                text TEXT NOT NULL,
                char_count INTEGER NOT NULL,
                extraction_status TEXT NOT NULL,
                FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE,
                UNIQUE(document_id, page_number)
            );

            CREATE TABLE IF NOT EXISTS chunks (
                id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL,
                page_number INTEGER NOT NULL,
                chunk_index INTEGER NOT NULL,
                section_heading TEXT,
                text TEXT NOT NULL,
                char_start INTEGER NOT NULL,
                char_end INTEGER NOT NULL,
                token_estimate INTEGER NOT NULL,
                FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_chunks_doc ON chunks(document_id);
            CREATE INDEX IF NOT EXISTS idx_chunks_doc_page ON chunks(document_id, page_number);

            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                document_id TEXT,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                grounding_status TEXT,
                abstained INTEGER DEFAULT 0,
                citations_json TEXT,
                retrieval_trace_json TEXT,
                latency_ms REAL,
                memory_rss_mb REAL,
                model_name TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS evaluation_runs (
                id TEXT PRIMARY KEY,
                label TEXT NOT NULL,
                phase TEXT NOT NULL,
                document_id TEXT,
                config_json TEXT NOT NULL,
                summary_json TEXT NOT NULL,
                hardware_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS evaluation_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                question_id TEXT NOT NULL,
                category TEXT NOT NULL,
                question TEXT NOT NULL,
                expected_answer TEXT NOT NULL,
                expected_pages_json TEXT,
                generated_answer TEXT NOT NULL,
                abstained INTEGER NOT NULL,
                grounding_status TEXT NOT NULL,
                citations_json TEXT,
                retrieved_pages_json TEXT,
                recall_at_k REAL,
                citation_valid INTEGER,
                correctness_score REAL,
                unsupported_claim INTEGER,
                latency_ms REAL,
                memory_rss_mb REAL,
                needs_human_review INTEGER DEFAULT 0,
                notes TEXT,
                FOREIGN KEY(run_id) REFERENCES evaluation_runs(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS runtime_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                level TEXT NOT NULL,
                component TEXT NOT NULL,
                message TEXT NOT NULL,
                meta_json TEXT,
                created_at TEXT NOT NULL
            );
            """
        )
        conn.commit()


@contextmanager
def get_db() -> Generator[sqlite3.Connection, None, None]:
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def log_event(level: str, component: str, message: str, meta: dict[str, Any] | None = None) -> None:
    try:
        with get_db() as conn:
            conn.execute(
                "INSERT INTO runtime_logs (level, component, message, meta_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (level.upper(), component, message, json.dumps(meta) if meta else None, utc_now_iso()),
            )
    except Exception:
        pass
