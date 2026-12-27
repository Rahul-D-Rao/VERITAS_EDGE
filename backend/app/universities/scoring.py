from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.core.config import UNIVERSITY_DIR

SCORING_WEIGHTS: dict[str, dict[str, Any]] = {
    "ai_ds_capability": {
        "label": "AI, Data Science & Relevant Academic Capability",
        "weight": 25,
        "description": "Dedicated B.Tech/M.Tech AI, DS, ML, Robotics programs, specialized schools, and AI curricula.",
    },
    "digital_infra": {
        "label": "Digital Infrastructure & Campus Technology",
        "weight": 20,
        "description": "Publicly documented GPU/HPC labs, smart classrooms, cloud/edge computing labs, and campus Wi-Fi/ERP.",
    },
    "research_ecosystem": {
        "label": "Research Ecosystem & Technical Resources",
        "weight": 15,
        "description": "AI research centers, patents, funded projects, NIRF research performance, and doctoral output.",
    },
    "industry_innovation": {
        "label": "Industry Partnerships, Innovation & Entrepreneurship",
        "weight": 15,
        "description": "Industry CoEs (NVIDIA/Intel/IBM/AWS/Microsoft/TCS), incubators, and startup ecosystems.",
    },
    "institutional_scale": {
        "label": "Institutional Resources & Scale",
        "weight": 10,
        "description": "Faculty strength, student scale, NAAC accreditation, campus footprint, and multi-campus reach.",
    },
    "governance_security": {
        "label": "Data Governance, Cybersecurity & AI Readiness",
        "weight": 15,
        "description": "Cybersecurity programs/labs, institutional privacy/IT policies, AI ethics centers, and compliance posture.",
    },
}


def compute_university_score(record: dict[str, Any]) -> dict[str, Any]:
    """
    Consistent 0-5 rubric -> weighted 100-point score.
    Weighted score = (rating / 5) * weight.
    Also computes evidence_completeness_pct independently so missing evidence is never disguised as zero capability.
    """
    ratings = record.get("ratings", {})
    evidence_flags = record.get("evidence_flags", {})
    weighted_breakdown: dict[str, float] = {}
    total_score = 0.0
    evidenced_count = 0

    for key, meta in SCORING_WEIGHTS.items():
        rating = float(ratings.get(key, 0.0))
        if rating < 0 or rating > 5:
            raise ValueError(f"Rating for {key} in {record.get('name')} must be between 0 and 5 (got {rating}).")
        w_score = round((rating / 5.0) * meta["weight"], 2)
        weighted_breakdown[key] = w_score
        total_score += w_score
        if evidence_flags.get(key, bool(record.get("sources"))):
            evidenced_count += 1

    completeness_pct = round((evidenced_count / len(SCORING_WEIGHTS)) * 100.0, 1)
    return {
        **record,
        "weighted_scores": weighted_breakdown,
        "overall_score": round(total_score, 2),
        "evidence_completeness_pct": completeness_pct,
    }


def load_ranked_universities() -> dict[str, Any]:
    path = UNIVERSITY_DIR / "india_25_private_universities.json"
    if not path.exists():
        return {"weights": SCORING_WEIGHTS, "universities": [], "count": 0, "top_five_summary": ""}
    raw = json.loads(path.read_text(encoding="utf-8"))
    scored = [compute_university_score(u) for u in raw.get("universities", [])]
    scored.sort(key=lambda x: (-x["overall_score"], -x["evidence_completeness_pct"], x["name"]))
    for rank, item in enumerate(scored, start=1):
        item["rank"] = rank
    return {
        "weights": SCORING_WEIGHTS,
        "metadata": raw.get("metadata", {}),
        "universities": scored,
        "count": len(scored),
        "top_five": scored[:5],
    }
