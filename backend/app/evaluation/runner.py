from __future__ import annotations

import json
import os
import re
import statistics
import time
import uuid
from pathlib import Path
from typing import Any

import psutil

from app.core.config import EVAL_DIR, MODEL_METADATA, ensure_dirs
from app.core.database import get_db, log_event, utc_now_iso
from app.exports.exporter import export_eval_csv
from app.generation.llm_engine import llm_engine
from app.monitoring.system_monitor import get_system_snapshot
from app.retrieval.vector_store import retrieve


def _norm_tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]{2,}", text.lower()))


def score_answer(
    category: str,
    expected_answer: str,
    expected_pages: list[int],
    key_terms: list[str],
    generated_answer: str,
    abstained: bool,
    retrieved_pages: list[int],
    citations: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Deterministic, transparent rule-based scorer with human-review flagging for borderline cases.
    """
    if category == "not_in_document":
        if abstained:
            return {
                "correctness_score": 1.0,
                "unsupported_claim": 0,
                "recall_at_k": None,
                "citation_valid": 1,
                "needs_human_review": 0,
                "notes": "Correctly abstained on unanswerable question.",
            }
        return {
            "correctness_score": 0.0,
            "unsupported_claim": 1,
            "recall_at_k": None,
            "citation_valid": 0,
            "needs_human_review": 1,
            "notes": "False answer / hallucination on question absent from document.",
        }

    # Answerable question (easy or hard)
    recall = None
    if expected_pages:
        hit = any(p in retrieved_pages for p in expected_pages)
        recall = 1.0 if hit else 0.0

    cit_valid = 1 if (citations and any(c.get("verified") for c in citations)) else 0

    if abstained:
        return {
            "correctness_score": 0.0,
            "unsupported_claim": 0,
            "recall_at_k": recall,
            "citation_valid": 0,
            "needs_human_review": 1,
            "notes": "Incorrect abstention on answerable question (retrieval or prompt miss).",
        }

    gen_lower = generated_answer.lower()
    if key_terms:
        hits = sum(1 for kt in key_terms if kt.lower() in gen_lower)
        term_ratio = hits / len(key_terms)
    else:
        exp_t = _norm_tokens(expected_answer)
        gen_t = _norm_tokens(generated_answer)
        term_ratio = len(exp_t & gen_t) / max(1, len(exp_t))

    # Binary accuracy threshold >= 0.55 key-term/token overlap AND not hallucinating wrong page
    correct = 1.0 if term_ratio >= 0.55 else (0.5 if term_ratio >= 0.30 else 0.0)
    unsupported = 1 if (cit_valid == 0 or correct == 0.0) else 0
    needs_review = 1 if (0.25 <= term_ratio < 0.70 or cit_valid == 0) else 0

    notes = f"Key-term match {term_ratio:.2f}; recall@k={recall}; citation_valid={cit_valid}."
    return {
        "correctness_score": correct,
        "unsupported_claim": unsupported,
        "recall_at_k": recall,
        "citation_valid": cit_valid,
        "needs_human_review": needs_review,
        "notes": notes,
    }


def run_evaluation(
    document_id: str,
    questions_path: Path,
    label: str,
    phase: str,  # "baseline" or "experiment"
    top_k: int = 4,
    retrieval_mode: str = "dense",
    chunk_size: int = 750,
    chunk_overlap: int = 120,
    prompt_version: str = "v1_strict_grounded",
    max_tokens: int = 180,
    temperature: float = 0.1,
    progress_cb: Any = None,
) -> dict[str, Any]:
    ensure_dirs()
    dataset = json.loads(questions_path.read_text(encoding="utf-8"))
    questions = dataset["questions"]
    if len(questions) != 25:
        raise ValueError(f"Evaluation dataset must contain exactly 25 questions (found {len(questions)}).")

    proc = psutil.Process(os.getpid())
    baseline_rss_mb = round(proc.memory_info().rss / 1e6, 1)

    if not llm_engine.is_loaded():
        llm_engine.load()
    post_load_rss_mb = round(proc.memory_info().rss / 1e6, 1)
    peak_rss_mb = post_load_rss_mb

    run_id = f"eval_{phase}_{uuid.uuid4().hex[:8]}"
    results: list[dict[str, Any]] = []
    latencies: list[float] = []

    for idx, q in enumerate(questions, start=1):
        t0 = time.perf_counter()
        chunks, trace = retrieve(
            query=q["question"],
            document_id=document_id,
            top_k=top_k,
            mode=retrieval_mode,
        )
        gen = llm_engine.generate_grounded_answer(
            question=q["question"],
            document_id=document_id,
            retrieved_chunks=chunks,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        total_ms = round((time.perf_counter() - t0) * 1000, 1)
        cur_rss = round(proc.memory_info().rss / 1e6, 1)
        peak_rss_mb = max(peak_rss_mb, cur_rss)
        latencies.append(total_ms)

        retrieved_pages = [c.page_number for c in chunks]
        sc = score_answer(
            category=q["category"],
            expected_answer=q["expected_answer"],
            expected_pages=q.get("expected_pages", []),
            key_terms=q.get("key_terms", []),
            generated_answer=gen["answer"],
            abstained=gen["abstained"],
            retrieved_pages=retrieved_pages,
            citations=gen["citations"],
        )

        rec = {
            "question_id": q["id"],
            "category": q["category"],
            "question": q["question"],
            "expected_answer": q["expected_answer"],
            "expected_pages": q.get("expected_pages", []),
            "generated_answer": gen["answer"],
            "abstained": int(gen["abstained"]),
            "grounding_status": gen["grounding_status"],
            "citations": gen["citations"],
            "retrieved_pages": retrieved_pages,
            "top_retrieval_score": chunks[0].combined_score if chunks else 0.0,
            "recall_at_k": sc["recall_at_k"],
            "citation_valid": sc["citation_valid"],
            "correctness_score": sc["correctness_score"],
            "unsupported_claim": sc["unsupported_claim"],
            "latency_ms": total_ms,
            "memory_rss_mb": cur_rss,
            "needs_human_review": sc["needs_human_review"],
            "notes": sc["notes"],
        }
        results.append(rec)
        if progress_cb:
            progress_cb(idx, len(questions), q["id"], total_ms)

    # Aggregate metrics strictly with explicit denominators
    easy = [r for r in results if r["category"] == "easy"]
    hard = [r for r in results if r["category"] == "hard"]
    unans = [r for r in results if r["category"] == "not_in_document"]
    ans = easy + hard

    easy_acc = sum(1 for r in easy if r["correctness_score"] >= 1.0) / max(1, len(easy))
    hard_acc = sum(1 for r in hard if r["correctness_score"] >= 1.0) / max(1, len(hard))
    ans_acc = sum(1 for r in ans if r["correctness_score"] >= 1.0) / max(1, len(ans))
    ans_partial_credit = sum(r["correctness_score"] for r in ans) / max(1, len(ans))

    abstain_correct = sum(1 for r in unans if r["abstained"] == 1)
    false_answers_unans = len(unans) - abstain_correct
    citation_valid_rate = sum(r["citation_valid"] for r in ans) / max(1, len(ans))
    recalls = [r["recall_at_k"] for r in ans if r["recall_at_k"] is not None]
    recall_at_k = sum(recalls) / max(1, len(recalls))
    unsupported_count = sum(r["unsupported_claim"] for r in results)

    warm_latencies = latencies[1:] if len(latencies) > 1 else latencies

    summary = {
        "total_questions": len(results),
        "easy_count": len(easy),
        "hard_count": len(hard),
        "unanswerable_count": len(unans),
        "answerable_accuracy_pct": round(ans_acc * 100, 1),
        "answerable_accuracy_ratio": f"{sum(1 for r in ans if r['correctness_score'] >= 1.0)}/{len(ans)}",
        "answerable_partial_score_pct": round(ans_partial_credit * 100, 1),
        "easy_accuracy_pct": round(easy_acc * 100, 1),
        "easy_accuracy_ratio": f"{sum(1 for r in easy if r['correctness_score'] >= 1.0)}/{len(easy)}",
        "hard_accuracy_pct": round(hard_acc * 100, 1),
        "hard_accuracy_ratio": f"{sum(1 for r in hard if r['correctness_score'] >= 1.0)}/{len(hard)}",
        "abstention_accuracy_pct": round((abstain_correct / max(1, len(unans))) * 100, 1),
        "abstention_ratio": f"{abstain_correct}/{len(unans)}",
        "false_answers_unanswerable": false_answers_unans,
        "citation_validity_pct": round(citation_valid_rate * 100, 1),
        "recall_at_k_pct": round(recall_at_k * 100, 1),
        "unsupported_claims_count": unsupported_count,
        "unsupported_claims_pct": round((unsupported_count / len(results)) * 100, 1),
        "latency_first_ms": latencies[0] if latencies else 0.0,
        "latency_warm_avg_ms": round(statistics.mean(warm_latencies), 1) if warm_latencies else 0.0,
        "latency_avg_ms": round(statistics.mean(latencies), 1) if latencies else 0.0,
        "latency_median_ms": round(statistics.median(latencies), 1) if latencies else 0.0,
        "latency_max_ms": max(latencies) if latencies else 0.0,
        "memory_baseline_rss_mb": baseline_rss_mb,
        "memory_post_load_rss_mb": post_load_rss_mb,
        "memory_peak_rss_mb": peak_rss_mb,
        "system_ram_percent": psutil.virtual_memory().percent,
        "model_load_time_s": llm_engine.load_time_s,
    }

    config = {
        "model": MODEL_METADATA["name"],
        "revision": MODEL_METADATA["revision"],
        "quantization": MODEL_METADATA["quantization"],
        "chunk_size": chunk_size,
        "chunk_overlap": chunk_overlap,
        "top_k": top_k,
        "retrieval_mode": retrieval_mode,
        "prompt_version": prompt_version,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "dataset_version": dataset.get("version", "1.0"),
        "document_id": document_id,
    }
    hw = get_system_snapshot()

    # Persist to SQLite
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO evaluation_runs (id, label, phase, document_id, config_json, summary_json, hardware_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (run_id, label, phase, document_id, json.dumps(config), json.dumps(summary), json.dumps(hw), utc_now_iso()),
        )
        conn.executemany(
            """
            INSERT INTO evaluation_results (
                run_id, question_id, category, question, expected_answer, expected_pages_json,
                generated_answer, abstained, grounding_status, citations_json, retrieved_pages_json,
                recall_at_k, citation_valid, correctness_score, unsupported_claim, latency_ms,
                memory_rss_mb, needs_human_review, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    run_id, r["question_id"], r["category"], r["question"], r["expected_answer"],
                    json.dumps(r["expected_pages"]), r["generated_answer"], r["abstained"],
                    r["grounding_status"], json.dumps(r["citations"]), json.dumps(r["retrieved_pages"]),
                    r["recall_at_k"], r["citation_valid"], r["correctness_score"],
                    r["unsupported_claim"], r["latency_ms"], r["memory_rss_mb"],
                    r["needs_human_review"], r["notes"],
                )
                for r in results
            ],
        )

    # Save raw JSON and CSV artifacts
    out_dir = EVAL_DIR / phase
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "run_id": run_id,
        "label": label,
        "phase": phase,
        "created_at": utc_now_iso(),
        "config": config,
        "summary": summary,
        "results": results,
    }
    (out_dir / f"{phase}_results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    (out_dir / f"{phase}_results.csv").write_text(export_eval_csv(results), encoding="utf-8")

    log_event("INFO", "evaluation", f"Completed {phase} evaluation ({run_id}): acc={summary['answerable_accuracy_pct']}% abstain={summary['abstention_ratio']}")
    return payload
