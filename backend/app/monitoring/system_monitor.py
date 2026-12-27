from __future__ import annotations

import os
import platform
import shutil
from typing import Any

import psutil

from app.core.config import (
    BASE_DIR,
    DB_PATH,
    EMBEDDING_METADATA,
    LOCAL_STORE_DIR,
    MODEL_METADATA,
)
from app.generation.llm_engine import llm_engine
from app.retrieval.vector_store import get_index_stats


def get_system_snapshot() -> dict[str, Any]:
    mem = psutil.virtual_memory()
    disk = shutil.disk_usage(BASE_DIR)
    proc = psutil.Process(os.getpid())
    cpu_pct = psutil.cpu_percent(interval=0.1)

    return {
        "os": f"{platform.system()} {platform.release()}",
        "os_version": platform.version(),
        "machine": platform.machine(),
        "processor": platform.processor() or "x86_64",
        "python_version": platform.python_version(),
        "cpu_cores_physical": psutil.cpu_count(logical=False) or 1,
        "cpu_cores_logical": psutil.cpu_count(logical=True) or 1,
        "cpu_usage_pct": round(cpu_pct, 1),
        "ram_total_gb": round(mem.total / (1024**3), 2),
        "ram_used_gb": round(mem.used / (1024**3), 2),
        "ram_available_gb": round(mem.available / (1024**3), 2),
        "ram_percent": round(mem.percent, 1),
        "process_rss_mb": round(proc.memory_info().rss / 1e6, 1),
        "disk_total_gb": round(disk.total / (1024**3), 2),
        "disk_free_gb": round(disk.free / (1024**3), 2),
        "gpu_detected": False,
        "gpu_note": "CPU-only inference runtime (no dedicated NVIDIA/CUDA GPU in this execution environment).",
        "model": {
            **MODEL_METADATA,
            "file_present": llm_engine.model_exists(),
            "loaded": llm_engine.is_loaded(),
            "load_time_s": llm_engine.load_time_s,
            "load_rss_mb": llm_engine.load_rss_mb,
            "n_ctx": llm_engine.n_ctx,
            "n_threads": llm_engine.n_threads,
        },
        "embedding": EMBEDDING_METADATA,
        "vector_store": get_index_stats(),
        "privacy": {
            "bind_host": "127.0.0.1 (localhost only)",
            "external_llm_calls": False,
            "external_embedding_calls": False,
            "telemetry_enabled": False,
            "local_data_dir": str(LOCAL_STORE_DIR),
            "sqlite_db_path": str(DB_PATH),
            "security_note": (
                "Local inference prevents transmission of documents and prompts to cloud AI services. "
                "It does not by itself guarantee full endpoint security; disk encryption, OS updates, "
                "user access controls, and firewall rules remain essential."
            ),
        },
    }
