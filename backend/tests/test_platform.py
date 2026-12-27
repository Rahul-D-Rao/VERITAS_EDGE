from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import EVAL_DIR, MODEL_METADATA
from app.core.database import get_db, init_db
from app.document_processing.chunker import chunk_pages
from app.document_processing.pdf_processor import ExtractedPage, sanitize_filename
from app.evaluation.runner import score_answer
from app.exports.exporter import export_universities_csv, export_universities_xlsx_bytes
from app.generation.citation_validator import validate_citations
from app.generation.llm_engine import ABSTENTION_TEXT, llm_engine
from app.retrieval.query_analysis import has_sufficient_evidence
from app.retrieval.vector_store import retrieve
from app.universities.scoring import SCORING_WEIGHTS, compute_university_score, load_ranked_universities


def test_model_under_4b_compliance():
    assert MODEL_METADATA["license"] == "Apache-2.0"
    assert "3.8B" in MODEL_METADATA["parameters_combined"]
    assert MODEL_METADATA["quantization"] == "Q4_K_M"


def test_sanitize_filename_blocks_traversal():
    assert sanitize_filename("../../etc/passwd") == "passwd.pdf"
    assert sanitize_filename("my report (final).pdf").endswith(".pdf")


def test_page_preserving_chunker():
    pages = [
        ExtractedPage(page_number=1, text="SEMESTER I\n\n" + ("Course A description. " * 30), char_count=660, extraction_status="ok"),
        ExtractedPage(page_number=2, text="UNIT I\n\n" + ("Machine Learning topic. " * 25), char_count=600, extraction_status="ok"),
    ]
    chunks = chunk_pages("testdoc", pages, chunk_size=350, chunk_overlap=50)
    assert len(chunks) >= 3
    assert all(c.page_number in (1, 2) for c in chunks)
    assert {c.page_number for c in chunks} == {1, 2}


def test_retrieval_returns_relevant_pages_and_hybrid_beats_dense():
    init_db()
    with get_db() as conn:
        doc = conn.execute("SELECT id, page_count FROM documents LIMIT 1").fetchone()
    assert doc is not None
    assert doc["page_count"] >= 40

    dense_chunks, dense_trace = retrieve(
        "What is the total number of credits for the entire B.Tech AI and Data Science R22 program?",
        doc["id"],
        top_k=4,
        mode="dense",
    )
    hybrid_chunks, hybrid_trace = retrieve(
        "What is the total number of credits for the entire B.Tech AI and Data Science R22 program?",
        doc["id"],
        top_k=4,
        mode="hybrid",
    )
    assert len(dense_chunks) == 4
    assert len(hybrid_chunks) == 4
    assert 18 in hybrid_trace["pages_retrieved"], "Hybrid BM25+RRF should surface page 18 total credits table."


def test_hybrid_retrieval_covers_answerable_benchmark():
    dataset = json.loads((EVAL_DIR / "questions.json").read_text(encoding="utf-8"))
    with get_db() as conn:
        doc_id = conn.execute("SELECT id FROM documents LIMIT 1").fetchone()["id"]

    answerable = [q for q in dataset["questions"] if q["expected_pages"]]
    for question in answerable:
        chunks, trace = retrieve(question["question"], doc_id, top_k=4, mode="hybrid")
        assert set(trace["pages_retrieved"]) & set(question["expected_pages"]), question["id"]
        assert len(trace["pages_retrieved"]) == len(set(trace["pages_retrieved"]))

    prerequisite_question = next(q for q in answerable if q["id"] == "H04")
    chunks, _ = retrieve(prerequisite_question["question"], doc_id, top_k=4, mode="hybrid")
    evidence = "\n".join(chunk.text for chunk in chunks)
    assert "22AIC01" in evidence
    assert "22CSP01" in evidence


def test_irrelevant_retrieval_is_not_treated_as_answer_evidence():
    dataset = json.loads((EVAL_DIR / "questions.json").read_text(encoding="utf-8"))
    with get_db() as conn:
        doc_id = conn.execute("SELECT id FROM documents LIMIT 1").fetchone()["id"]

    unanswerable = [q for q in dataset["questions"] if q["category"] == "not_in_document"]
    for question in unanswerable:
        chunks, _ = retrieve(question["question"], doc_id, top_k=4, mode="hybrid")
        assert not has_sufficient_evidence(question["question"], [chunk.text for chunk in chunks]), question["id"]


def test_extractive_fallback_returns_relevant_cited_evidence_and_abstains(monkeypatch):
    with get_db() as conn:
        doc_id = conn.execute("SELECT id FROM documents LIMIT 1").fetchone()["id"]

    question = "What are the prerequisites listed for Algorithms (22AIC06) and Data Structures using C Laboratory (22AIP01)?"
    chunks, _ = retrieve(question, doc_id, top_k=4, mode="hybrid")

    def unavailable_model():
        raise RuntimeError("model runtime unavailable")

    monkeypatch.setattr(llm_engine, "load", unavailable_model)
    answer = llm_engine.generate_grounded_answer(question, doc_id, chunks)
    assert "22AIC01" in answer["answer"]
    assert "22CSP01" in answer["answer"]
    assert answer["grounding_status"] == "grounded"
    assert all(citation["verified"] for citation in answer["citations"])

    absent_question = "What is the annual tuition fee and hostel fee charged for B.Tech AI and Data Science students in INR?"
    absent_chunks, _ = retrieve(absent_question, doc_id, top_k=4, mode="hybrid")
    absent = llm_engine.generate_grounded_answer(absent_question, doc_id, absent_chunks)
    assert absent["abstained"] is True
    assert absent["answer"] == ABSTENTION_TEXT
    assert absent["citations"] == []


@pytest.mark.parametrize(
    ("question", "expected_code", "irrelevant_code"),
    [
        ("What is the course code for Blockchain Technology under Vertical IV (IoT)?", "22AIX32", "22AIX35"),
        ("What is the course code for Principles of Management under Management Electives?", "22GEA02", "22GEA03"),
    ],
)
def test_extractive_fallback_returns_matching_course_code(
    monkeypatch, question, expected_code, irrelevant_code
):
    with get_db() as conn:
        doc_id = conn.execute("SELECT id FROM documents LIMIT 1").fetchone()["id"]
    chunks, _ = retrieve(question, doc_id, top_k=4, mode="hybrid")

    def unavailable_model():
        raise RuntimeError("model runtime unavailable")

    monkeypatch.setattr(llm_engine, "load", unavailable_model)
    answer = llm_engine.generate_grounded_answer(question, doc_id, chunks)

    assert expected_code in answer["answer"]
    assert irrelevant_code not in answer["answer"]
    assert answer["grounding_status"] == "grounded"
    assert all(citation["verified"] for citation in answer["citations"])


def test_first_semester_syllabus_uses_matching_table_and_formats_all_courses(monkeypatch):
    with get_db() as conn:
        doc_id = conn.execute("SELECT id FROM documents LIMIT 1").fetchone()["id"]

    question = "What is the first semester syllabus?"
    chunks, trace = retrieve(question, doc_id, top_k=4, mode="hybrid")
    assert trace["pages_retrieved"] == [5, 5]
    assert [chunk.chunk_id.rsplit("_", 2)[-2:] for chunk in chunks] == [
        ["p5", "c12"],
        ["p5", "c13"],
    ]

    def unavailable_model():
        raise RuntimeError("model runtime unavailable")

    monkeypatch.setattr(llm_engine, "load", unavailable_model)
    answer = llm_engine.generate_grounded_answer(question, doc_id, chunks)

    for code in (
        "22MAN01", "22EYA01", "22MYB01", "22PYB01", "22CSC01", "22ECC01",
        "22GYA01", "22PYP01", "22CSP01", "22ECP01", "22MAN03",
    ):
        assert code in answer["answer"]
    assert "Total: 22 credits" in answer["answer"]
    assert answer["grounding_status"] == "grounded"
    assert all(citation["page_number"] == 5 and citation["verified"] for citation in answer["citations"])


def test_citation_validation_rejects_out_of_bounds_page():
    init_db()
    with get_db() as conn:
        doc_id = conn.execute("SELECT id FROM documents LIMIT 1").fetchone()["id"]
    cits, status = validate_citations(
        document_id=doc_id,
        raw_citations=[{"page": 9999, "quote": "Invented text"}],
        retrieved_chunks=[],
        abstained=False,
    )
    assert status == "unverified"
    assert cits[0]["verified"] is False


def test_abstention_scoring():
    res = score_answer(
        category="not_in_document",
        expected_answer="I could not find sufficient evidence",
        expected_pages=[],
        key_terms=[],
        generated_answer="I could not find sufficient evidence to answer this question in the selected document.",
        abstained=True,
        retrieved_pages=[1, 2],
        citations=[],
    )
    assert res["correctness_score"] == 1.0
    assert res["unsupported_claim"] == 0

    bad = score_answer(
        category="not_in_document",
        expected_answer="I could not find sufficient evidence",
        expected_pages=[],
        key_terms=[],
        generated_answer="The tuition fee is Rs. 1,50,000 per year.",
        abstained=False,
        retrieved_pages=[1, 2],
        citations=[],
    )
    assert bad["correctness_score"] == 0.0
    assert bad["unsupported_claim"] == 1


def test_evaluation_dataset_distribution():
    ds = json.loads((EVAL_DIR / "questions.json").read_text(encoding="utf-8"))
    qs = ds["questions"]
    assert len(qs) == 25
    assert sum(1 for q in qs if q["category"] == "easy") == 10
    assert sum(1 for q in qs if q["category"] == "hard") == 10
    assert sum(1 for q in qs if q["category"] == "not_in_document") == 5


def test_university_weights_and_scoring_and_exports():
    assert sum(w["weight"] for w in SCORING_WEIGHTS.values()) == 100
    data = load_ranked_universities()
    assert data["count"] == 25
    assert data["universities"][0]["rank"] == 1
    assert data["universities"][0]["overall_score"] >= data["universities"][-1]["overall_score"]

    # Formula check
    sample = {
        "name": "Test Univ",
        "ratings": {k: 5 for k in SCORING_WEIGHTS},
        "evidence_flags": {k: True for k in SCORING_WEIGHTS},
        "sources": [{"url": "https://example.edu"}],
    }
    scored = compute_university_score(sample)
    assert scored["overall_score"] == 100.0
    assert scored["evidence_completeness_pct"] == 100.0

    csv_out = export_universities_csv(data)
    assert "Shiv Nadar University" in csv_out
    xlsx_bytes = export_universities_xlsx_bytes(data)
    assert xlsx_bytes[:2] == b"PK" and len(xlsx_bytes) > 5000
