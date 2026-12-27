from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.core.config import (
    ALLOWED_EXTENSIONS,
    BASE_DIR,
    DEFAULT_RAG_CONFIG,
    EVAL_DIR,
    FRONTEND_DIST_DIR,
    MAX_UPLOAD_SIZE_MB,
    PITCH_DIR,
    UPLOADS_DIR,
    ensure_dirs,
)
from app.core.database import get_db, init_db, log_event, utc_now_iso
from app.document_processing.pdf_processor import render_page_png, sanitize_filename
from app.document_processing.service import ingest_pdf_file, reindex_document, remove_document
from app.exports.exporter import export_eval_csv, export_universities_csv, export_universities_xlsx_bytes
from app.generation.llm_engine import llm_engine
from app.monitoring.system_monitor import get_system_snapshot
from app.retrieval.vector_store import retrieve
from app.universities.scoring import load_ranked_universities

ensure_dirs()
init_db()

app = FastAPI(
    title="On-Device AI Intelligence Platform",
    description="Local-first document intelligence, RAG evaluation lab, Indian private university research, and executive pitch workspace.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173", "http://127.0.0.1:8000", "http://localhost:8000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class QueryRequest(BaseModel):
    document_id: str
    question: str = Field(..., min_length=2, max_length=1000)
    conversation_id: str | None = None
    top_k: int = Field(default=DEFAULT_RAG_CONFIG["top_k"], ge=1, le=10)
    retrieval_mode: str = Field(default=DEFAULT_RAG_CONFIG["retrieval_mode"], pattern="^(dense|hybrid)$")
    page_filter: int | None = Field(default=None, ge=1)
    max_tokens: int = Field(default=220, ge=40, le=512)
    temperature: float = Field(default=0.1, ge=0.0, le=1.0)


class ReindexRequest(BaseModel):
    chunk_size: int = Field(default=750, ge=200, le=2000)
    chunk_overlap: int = Field(default=120, ge=0, le=600)


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "local_only": True, "model_present": llm_engine.model_exists(), "model_loaded": llm_engine.is_loaded()}

@app.head("/api/health")
def health_head() -> Response:
    return Response(status_code=200)


@app.get("/api/system")
def system_status() -> dict[str, Any]:
    return get_system_snapshot()


@app.post("/api/model/load")
def load_model() -> dict[str, Any]:
    try:
        return llm_engine.load()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/model/unload")
def unload_model() -> dict[str, Any]:
    llm_engine.unload()
    return {"status": "unloaded"}


@app.get("/api/logs")
def get_logs(limit: int = Query(default=60, ge=1, le=300)) -> dict[str, Any]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, level, component, message, meta_json, created_at FROM runtime_logs ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return {
        "logs": [
            {
                "id": r["id"],
                "level": r["level"],
                "component": r["component"],
                "message": r["message"],
                "meta": json.loads(r["meta_json"]) if r["meta_json"] else None,
                "created_at": r["created_at"],
            }
            for r in rows
        ]
    }


@app.get("/api/documents")
def list_documents() -> dict[str, Any]:
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT id, title, filename, sha256, file_size_bytes, page_count, non_empty_pages,
                   chunk_count, source_url, publication_info, license_info, retrieval_date,
                   status, needs_ocr, chunk_size, chunk_overlap, created_at, last_accessed_at
            FROM documents ORDER BY created_at DESC
            """
        ).fetchall()
    return {"documents": [dict(r) for r in rows]}


@app.post("/api/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    source_url: str | None = Form(default=None),
    chunk_size: int = Form(default=750),
    chunk_overlap: int = Form(default=120),
) -> dict[str, Any]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Only PDF files are supported (got {ext}).")

    safe_name = f"tmp_{uuid.uuid4().hex[:8]}_{sanitize_filename(file.filename)}"
    tmp_path = UPLOADS_DIR / safe_name
    size = 0
    max_bytes = MAX_UPLOAD_SIZE_MB * 1024 * 1024
    try:
        with open(tmp_path, "wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > max_bytes:
                    raise HTTPException(status_code=413, detail=f"File exceeds {MAX_UPLOAD_SIZE_MB} MB limit.")
                out.write(chunk)
        result = ingest_pdf_file(
            source_path=tmp_path,
            title_override=title,
            source_url=source_url,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            copy_to_uploads=True,
        )
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        tmp_path.unlink(missing_ok=True)


@app.post("/api/documents/{document_id}/reindex")
def reindex_doc(document_id: str, req: ReindexRequest) -> dict[str, Any]:
    try:
        return reindex_document(document_id, req.chunk_size, req.chunk_overlap)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/documents/{document_id}")
def delete_doc(document_id: str) -> dict[str, Any]:
    if not remove_document(document_id):
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"deleted": True, "document_id": document_id}


@app.get("/api/documents/{document_id}/pages/{page_number}")
def get_page_text(document_id: str, page_number: int) -> dict[str, Any]:
    with get_db() as conn:
        row = conn.execute(
            "SELECT page_number, text, char_count, extraction_status FROM pages WHERE document_id = ? AND page_number = ?",
            (document_id, page_number),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Page not found.")
    return dict(row)


@app.get("/api/documents/{document_id}/pages/{page_number}/render")
def render_pdf_page(document_id: str, page_number: int, dpi: int = Query(default=120, ge=72, le=200)) -> Response:
    with get_db() as conn:
        row = conn.execute("SELECT file_path, page_count FROM documents WHERE id = ?", (document_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Document not found.")
    try:
        png_bytes = render_page_png(Path(row["file_path"]), page_number, dpi=dpi)
        return Response(content=png_bytes, media_type="image/png", headers={"Cache-Control": "public, max-age=3600"})
    except IndexError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/conversations")
def list_conversations(document_id: str | None = None) -> dict[str, Any]:
    with get_db() as conn:
        if document_id:
            rows = conn.execute(
                "SELECT * FROM conversations WHERE document_id = ? ORDER BY updated_at DESC", (document_id,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM conversations ORDER BY updated_at DESC").fetchall()
    return {"conversations": [dict(r) for r in rows]}


@app.get("/api/conversations/{conversation_id}/messages")
def get_conversation_messages(conversation_id: str) -> dict[str, Any]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC", (conversation_id,)
        ).fetchall()
    messages = []
    for r in rows:
        d = dict(r)
        d["citations"] = json.loads(d.pop("citations_json") or "[]")
        d["retrieval_trace"] = json.loads(d.pop("retrieval_trace_json") or "null")
        d["abstained"] = bool(d["abstained"])
        messages.append(d)
    return {"messages": messages}


@app.post("/api/query")
def query_document(req: QueryRequest) -> dict[str, Any]:
    with get_db() as conn:
        doc = conn.execute("SELECT id, title, page_count FROM documents WHERE id = ?", (req.document_id,)).fetchone()
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found.")
        conn.execute("UPDATE documents SET last_accessed_at = ? WHERE id = ?", (utc_now_iso(), req.document_id))

    try:
        chunks, trace = retrieve(
            query=req.question,
            document_id=req.document_id,
            top_k=req.top_k,
            mode=req.retrieval_mode,
            page_filter=req.page_filter,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    gen = llm_engine.generate_grounded_answer(
        question=req.question,
        document_id=req.document_id,
        retrieved_chunks=chunks,
        max_tokens=req.max_tokens,
        temperature=req.temperature,
    )

    conv_id = req.conversation_id or f"conv_{uuid.uuid4().hex[:10]}"
    now = utc_now_iso()
    retrieved_payload = [
        {
            "chunk_id": c.chunk_id,
            "page_number": c.page_number,
            "section_heading": c.section_heading,
            "text": c.text,
            "dense_score": c.dense_score,
            "lexical_score": c.lexical_score,
            "combined_score": c.combined_score,
            "rank": c.rank,
            "retrieval_mode": c.retrieval_mode,
        }
        for c in chunks
    ]
    full_trace = {**trace, "chunks": retrieved_payload}

    with get_db() as conn:
        exists = conn.execute("SELECT id FROM conversations WHERE id = ?", (conv_id,)).fetchone()
        if not exists:
            title = req.question.strip()[:64]
            conn.execute(
                "INSERT INTO conversations (id, document_id, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (conv_id, req.document_id, title, now, now),
            )
        else:
            conn.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conv_id))

        conn.execute(
            "INSERT INTO messages (id, conversation_id, role, content, created_at) VALUES (?, ?, 'user', ?, ?)",
            (f"msg_{uuid.uuid4().hex[:10]}", conv_id, req.question, now),
        )
        asst_id = f"msg_{uuid.uuid4().hex[:10]}"
        conn.execute(
            """
            INSERT INTO messages (
                id, conversation_id, role, content, grounding_status, abstained,
                citations_json, retrieval_trace_json, latency_ms, memory_rss_mb, model_name, created_at
            ) VALUES (?, ?, 'assistant', ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                asst_id, conv_id, gen["answer"], gen["grounding_status"],
                1 if gen["abstained"] else 0, json.dumps(gen["citations"]),
                json.dumps(full_trace), gen["latency_ms"], gen["memory_rss_mb"],
                gen["model_name"], utc_now_iso(),
            ),
        )

    return {
        "conversation_id": conv_id,
        "message_id": asst_id,
        "document_id": req.document_id,
        "document_title": doc["title"],
        "question": req.question,
        **gen,
        "retrieval_trace": full_trace,
    }


@app.get("/api/evaluation/questions")
def get_eval_questions() -> dict[str, Any]:
    q_path = EVAL_DIR / "questions.json"
    if not q_path.exists():
        return {"questions": [], "count": 0}
    return json.loads(q_path.read_text(encoding="utf-8"))


@app.get("/api/evaluation/runs")
def list_eval_runs() -> dict[str, Any]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, label, phase, document_id, config_json, summary_json, created_at FROM evaluation_runs ORDER BY created_at DESC"
        ).fetchall()
    runs = []
    for r in rows:
        runs.append({
            "id": r["id"],
            "label": r["label"],
            "phase": r["phase"],
            "document_id": r["document_id"],
            "config": json.loads(r["config_json"]),
            "summary": json.loads(r["summary_json"]),
            "created_at": r["created_at"],
        })
    return {"runs": runs}


@app.get("/api/evaluation/runs/{run_id}")
def get_eval_run_detail(run_id: str) -> dict[str, Any]:
    with get_db() as conn:
        run = conn.execute("SELECT * FROM evaluation_runs WHERE id = ?", (run_id,)).fetchone()
        if not run:
            raise HTTPException(status_code=404, detail="Evaluation run not found.")
        res_rows = conn.execute(
            "SELECT * FROM evaluation_results WHERE run_id = ? ORDER BY id ASC", (run_id,)
        ).fetchall()
    results = []
    for r in res_rows:
        results.append({
            "question_id": r["question_id"],
            "category": r["category"],
            "question": r["question"],
            "expected_answer": r["expected_answer"],
            "expected_pages": json.loads(r["expected_pages_json"] or "[]"),
            "generated_answer": r["generated_answer"],
            "abstained": bool(r["abstained"]),
            "grounding_status": r["grounding_status"],
            "citations": json.loads(r["citations_json"] or "[]"),
            "retrieved_pages": json.loads(r["retrieved_pages_json"] or "[]"),
            "recall_at_k": r["recall_at_k"],
            "citation_valid": bool(r["citation_valid"]),
            "correctness_score": r["correctness_score"],
            "unsupported_claim": bool(r["unsupported_claim"]),
            "latency_ms": r["latency_ms"],
            "memory_rss_mb": r["memory_rss_mb"],
            "needs_human_review": bool(r["needs_human_review"]),
            "notes": r["notes"],
        })
    return {
        "id": run["id"],
        "label": run["label"],
        "phase": run["phase"],
        "config": json.loads(run["config_json"]),
        "summary": json.loads(run["summary_json"]),
        "hardware": json.loads(run["hardware_json"]),
        "created_at": run["created_at"],
        "results": results,
    }


@app.get("/api/evaluation/artifacts")
def get_eval_artifacts() -> dict[str, Any]:
    out: dict[str, Any] = {"baseline": None, "experiment": None, "failures": None}
    b_path = EVAL_DIR / "baseline" / "baseline_results.json"
    e_path = EVAL_DIR / "experiment" / "experiment_results.json"
    f_path = EVAL_DIR / "reports" / "failure_analysis.json"
    if b_path.exists():
        out["baseline"] = json.loads(b_path.read_text(encoding="utf-8"))
    if e_path.exists():
        out["experiment"] = json.loads(e_path.read_text(encoding="utf-8"))
    if f_path.exists():
        out["failures"] = json.loads(f_path.read_text(encoding="utf-8"))
    return out


@app.get("/api/evaluation/export/{phase}")
def export_eval_artifact(phase: str, fmt: str = Query(default="csv", pattern="^(csv|json)$")) -> Response:
    if phase not in ("baseline", "experiment"):
        raise HTTPException(status_code=400, detail="Phase must be baseline or experiment.")
    path = EVAL_DIR / phase / f"{phase}_results.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"No {phase} evaluation results found.")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if fmt == "json":
        return Response(
            content=json.dumps(payload, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{phase}_results.json"'},
        )
    csv_text = export_eval_csv(payload.get("results", []))
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{phase}_results.csv"'},
    )


@app.get("/api/universities")
def get_universities() -> dict[str, Any]:
    return load_ranked_universities()


@app.get("/api/universities/export")
def export_universities(fmt: str = Query(default="xlsx", pattern="^(csv|xlsx|json)$")) -> Response:
    data = load_ranked_universities()
    if fmt == "json":
        return Response(
            content=json.dumps(data, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="india_25_private_universities.json"'},
        )
    if fmt == "csv":
        return PlainTextResponse(
            content=export_universities_csv(data),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="india_25_private_universities.csv"'},
        )
    xlsx_bytes = export_universities_xlsx_bytes(data)
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="india_25_private_universities.xlsx"'},
    )


@app.get("/api/pitch")
def get_pitch_assets() -> dict[str, Any]:
    script_path = PITCH_DIR / "script" / "three_minute_pitch_script.md"
    storyboard_path = PITCH_DIR / "storyboard" / "storyboard.json"
    video_path = PITCH_DIR / "renders" / "on_device_ai_pitch_3min.mp4"
    return {
        "script_md": script_path.read_text(encoding="utf-8") if script_path.exists() else "",
        "storyboard": json.loads(storyboard_path.read_text(encoding="utf-8")) if storyboard_path.exists() else {"scenes": []},
        "video_exists": video_path.exists(),
        "video_filename": video_path.name if video_path.exists() else None,
        "video_size_mb": round(video_path.stat().st_size / 1e6, 2) if video_path.exists() else 0.0,
    }


@app.get("/api/pitch/video")
def stream_pitch_video() -> FileResponse:
    video_path = PITCH_DIR / "renders" / "on_device_ai_pitch_3min.mp4"
    if not video_path.exists():
        raise HTTPException(status_code=404, detail="Pitch video not rendered yet.")
    return FileResponse(path=video_path, media_type="video/mp4", filename=video_path.name)


# Serve built frontend static files when present
if FRONTEND_DIST_DIR.exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.head("/{full_path:path}")
    def serve_spa_head(full_path: str) -> Response:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found.")
        candidate = FRONTEND_DIST_DIR / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST_DIR / "index.html"))

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str) -> Response:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found.")
        candidate = FRONTEND_DIST_DIR / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST_DIR / "index.html"))
