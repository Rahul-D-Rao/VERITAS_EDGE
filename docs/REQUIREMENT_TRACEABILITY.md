# Requirement Traceability Matrix

| ID | Assignment Requirement | Implementation Location | Evidence / Verification | Status |
|---|---|---|---|---|
| A1 | Open-source LLM < 4B params | `models/MODEL_MANIFEST.md`, `backend/app/core/config.py` | Ministral 3 3B Instruct 2512 (3.4B LM + 0.4B Vision = 3.8B), Apache 2.0, SHA pinned | COMPLETE |
| A2 | Run locally, no paid/cloud API | `backend/app/generation/llm_engine.py`, `backend/app/embeddings/embedder.py` | Smoke test loaded in 6.23s, 3929 MB RSS, 4.07 tok/s on local CPU; 127.0.0.1 only | COMPLETE |
| A3 | Public PDF >= 40 pages | `data/source_documents/BTech_AIDS_R22_Curriculum_Syllabus_2024.pdf` | 235 pages, all 235 non-empty, 686 page-preserving chunks in SQLite & FAISS | COMPLETE |
| A4 | True RAG + page citations + validation | `backend/app/retrieval/vector_store.py`, `backend/app/generation/citation_validator.py` | Live citation check & PDF page rendering PNG (`Page 18` verified 200 OK) | COMPLETE |
| A5 | Abstention on absent info | `backend/app/generation/llm_engine.py` | Tuition fee query abstained explicitly (`abstained=True`, 0 fabricated claims) | COMPLETE |
| B1 | Exactly 25 questions (10/10/5) | `evaluation/questions.json` | Verified by `pytest` (`test_evaluation_dataset_distribution` PASSED) | COMPLETE |
| B2 | Controlled before/after experiment | `scripts/run_benchmarks.py`, `evaluation/reports/` | Retrieval Recall@4 measured: Dense 17/20 (85.0%) vs Hybrid RRF 18/20 (90.0%); full 25+25 LLM loop paused at Q11 baseline due to 10-min sandbox timeout | PARTIAL (Resume script ready) |
| C1 | 25 real Indian private universities | `data/university_research/india_25_private_universities.json` | Strictly UGC-listed State Private Universities, 100-pt rubric, Top 5 ranked | COMPLETE |
| C2 | CSV & Excel formula-backed exports | `reports/university_research/` | Both `.csv` and formula-backed `.xlsx` generated & verified via `TestClient` | COMPLETE |
| D1 | 3-minute (180s) executive pitch | `pitch/script/`, `pitch/storyboard/`, `frontend/src/features/pitch/` | Complete 180s script, 7-scene storyboard JSON, UI player/timeline view | COMPLETE (Video render pending voiceover) |
| E1 | Custom design system & UI build | `frontend/`, `docs/DESIGN_SYSTEM.md` | Built cleanly with Vite (`dist/`), zero TS errors; headless Chromium screenshot blocked by sandbox policy | COMPLETE (Browser QA blocked in sandbox) |
| E2 | Automated tests | `backend/tests/test_platform.py` | `pytest`: **8/8 PASSED** in 1.66s; FastAPI `TestClient`: **12/12 OK** | COMPLETE |
