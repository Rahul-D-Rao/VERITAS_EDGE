from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[3]
DATA_DIR = BASE_DIR / "data"
SOURCE_DOCS_DIR = DATA_DIR / "source_documents"
LOCAL_STORE_DIR = DATA_DIR / "local_store"
UPLOADS_DIR = LOCAL_STORE_DIR / "uploads"
FAISS_DIR = LOCAL_STORE_DIR / "faiss"
DB_PATH = LOCAL_STORE_DIR / "platform.sqlite3"
LOGS_DIR = LOCAL_STORE_DIR / "logs"

MODELS_DIR = BASE_DIR / "models"
DEFAULT_LLM_FILENAME = "Ministral-3-3B-Instruct-2512-Q4_K_M.gguf"
DEFAULT_LLM_PATH = MODELS_DIR / DEFAULT_LLM_FILENAME
EMBEDDING_CACHE_DIR = MODELS_DIR / "embeddings_cache"
DEFAULT_EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"

EVAL_DIR = BASE_DIR / "evaluation"
UNIVERSITY_DIR = DATA_DIR / "university_research"
PITCH_DIR = BASE_DIR / "pitch"
REPORTS_DIR = BASE_DIR / "reports"
FRONTEND_DIST_DIR = BASE_DIR / "frontend" / "dist"

MAX_UPLOAD_SIZE_MB = 60
ALLOWED_EXTENSIONS = {".pdf"}

MODEL_METADATA = {
    "name": "Ministral 3 3B Instruct 2512",
    "repo": "mistralai/Ministral-3-3B-Instruct-2512-GGUF",
    "revision": "eb599d408350ea2bb60452cb86be7c7b2fc28227",
    "quantization": "Q4_K_M",
    "filename": DEFAULT_LLM_FILENAME,
    "license": "Apache-2.0",
    "parameters_lm": "3.4B",
    "parameters_vision": "0.4B (mmproj not loaded in text RAG mode)",
    "parameters_combined": "3.8B (< 4B verified)",
    "file_size_gb": 2.147,
    "sha256": "9ed150d4367e68df0ac8e1540f6ddc65b42d0ee26378329d1ecbca60f93fc5f8",
    "runtime": "llama-cpp-python (CPU, local-only)",
    "default_ctx": 2048,
    "default_max_tokens": 220,
    "default_temperature": 0.1,
}

EMBEDDING_METADATA = {
    "name": DEFAULT_EMBEDDING_MODEL,
    "license": "MIT",
    "dimensions": 384,
    "runtime": "fastembed / ONNX Runtime (local-only CPU)",
}

DEFAULT_RAG_CONFIG = {
    "chunk_size": 750,
    "chunk_overlap": 120,
    "top_k": 4,
    "retrieval_mode": "dense",  # "dense" or "hybrid"
    "min_score_threshold": 0.42,
    "prompt_version": "v1_strict_grounded",
}

def ensure_dirs() -> None:
    for d in [
        DATA_DIR, SOURCE_DOCS_DIR, LOCAL_STORE_DIR, UPLOADS_DIR,
        FAISS_DIR, LOGS_DIR, MODELS_DIR, EMBEDDING_CACHE_DIR,
        EVAL_DIR, UNIVERSITY_DIR, PITCH_DIR, REPORTS_DIR,
    ]:
        d.mkdir(parents=True, exist_ok=True)
