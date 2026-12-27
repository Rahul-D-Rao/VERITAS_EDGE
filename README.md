# Veritas Edge — On-Device AI Intelligence Platform

A local-first document intelligence workstation, controlled RAG evaluation laboratory, scored research database of 25 UGC-listed Indian State Private Universities, and three-minute executive pitch package built for the **AI & Data Science Internship Challenge**.

## Highlights
- **100% Local AI (< 4B Verified):** Runs `Ministral 3 3B Instruct 2512` (`Q4_K_M`, 2.147 GB, Apache 2.0, **3.4B LM + 0.4B Vision = 3.8B combined**) locally via `llama-cpp-python` on CPU — zero paid APIs, zero cloud LLMs, bound strictly to `127.0.0.1`.
- **Real Page-Preserving RAG:** Ingests a **235-page** public B.Tech AI & Data Science (R22) curriculum PDF into **686 page-preserving chunks** and a local 384-dim FAISS vector index (`BAAI/bge-small-en-v1.5`, MIT). Supports both **Dense FAISS** and **Hybrid BM25 + RRF** retrieval with live Retrieval Trace inspection, clickable PDF page rendering, citation verification, explicit abstention, and semester-specific course-list extraction.
- **Rigorous Benchmarking (Part B):** Verified 25-question dataset (`10 easy · 10 hard · 5 not in document`). Measured retrieval comparison confirms **Dense FAISS Recall@4 = 17/20 (85.0%)** vs. **Hybrid BM25+RRF Recall@4 = 18/20 (90.0%)**, recovering Page 18's total-credits summary table (`161` vs `163` AICTE recommended). Includes resumable benchmark script (`scripts/run_benchmarks.py`).
- **25 Indian State Private Universities (Part C):** Pure UGC-listed State Private Universities scored on a consistent 100-point rubric across 6 dimensions with separate Evidence Completeness %, Top-5 justification, CSV export, and **formula-backed Excel (`.xlsx`) workbook**.
- **Executive 3-Minute Pitch (Part D):** Complete 180-second timed script, storyboard JSON, and UI presentation view tailored for a University Vice Chancellor or CTO.
- **Original Design System:** Archival editorial research-instrument UI (`React + TypeScript + Vite + Framer Motion + Recharts`), free of generic purple/blue AI SaaS templates.

## Repository Structure
- `backend/` — FastAPI server, SQLite persistence, PyMuPDF extractor, page-preserving chunker, local `fastembed` embeddings, FAISS + BM25+RRF retrieval, `llama-cpp-python` engine, citation validator, benchmark runner, university scoring, CSV/XLSX exporters, `pytest` suite.
- `frontend/` — React + TypeScript + Vite + Motion web application (Ask & Verify, Document Library, Evaluation Lab, Before/After Experiments, India Top 25, 3-Min Pitch, System & Privacy).
- `data/source_documents/` — Public 235-page B.Tech AI & DS (R22) curriculum PDF.
- `data/university_research/` — 25 UGC-listed Indian State Private Universities JSON dataset.
- `evaluation/` — Verified 25-question dataset & partial/baseline logs.
- `models/` — `MODEL_MANIFEST.md` and SHA-256 checksum (GGUF weights excluded from git).
- `pitch/` — 180s script and storyboard JSON.
- `reports/` — Hardware compatibility report, CSV & formula-backed XLSX university scorecards.
- `scripts/` — `run_benchmarks.py`, `setup_windows.ps1`, `launch.bat`, `inspect_hardware.ps1`.
- `docs/` — `DESIGN_SYSTEM.md`, `REQUIREMENT_TRACEABILITY.md`, `PRIVACY.md`, `ONE_PAGE_REFLECTION.md`.

## Quick Start (Under 10 Minutes, Excluding Model Download)
```bash
# 1. Install backend dependencies
pip install -r requirements.txt

# 2. Download pinned GGUF model (2.15 GB, Apache 2.0) — see models/MODEL_MANIFEST.md
# 3. Build frontend
cd frontend && npm install && npm run build && cd ..

# 4. Run tests
python3 -m pytest backend/tests/test_platform.py -v

# 5. Launch local-only server (127.0.0.1:8000)
PYTHONPATH=backend python3 -m uvicorn app.api.main:app --host 127.0.0.1 --port 8000
```
On Windows, run `scripts\setup_windows.ps1` once, then double-click `scripts\launch.bat`.

## Privacy & Security Note
Document text, prompts, embeddings, and conversation history stay strictly on the local machine (`data/local_store/`). Local execution removes external cloud-transmission risk; it does not replace disk encryption, OS patching, user access controls, or endpoint security.
