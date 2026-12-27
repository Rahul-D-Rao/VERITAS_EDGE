from __future__ import annotations

import csv
import io
import json
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.universities.scoring import SCORING_WEIGHTS


def export_universities_csv(data: dict[str, Any]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    header = [
        "Rank", "University Name", "Category", "State", "City", "Official Website",
        "AI/DS Rating (0-5)", "Digital Infra Rating (0-5)", "Research Rating (0-5)",
        "Industry Rating (0-5)", "Scale Rating (0-5)", "Governance Rating (0-5)",
        "Overall Score (/100)", "Evidence Completeness (%)", "UGC Status", "Sources"
    ]
    writer.writerow(header)
    for u in data.get("universities", []):
        r = u.get("ratings", {})
        writer.writerow([
            u.get("rank"), u.get("name"), u.get("category"), u.get("state"), u.get("city"),
            u.get("website"),
            r.get("ai_ds_capability"), r.get("digital_infra"), r.get("research_ecosystem"),
            r.get("industry_innovation"), r.get("institutional_scale"), r.get("governance_security"),
            u.get("overall_score"), u.get("evidence_completeness_pct"),
            u.get("eligibility_evidence"),
            " | ".join(s.get("url", "") for s in u.get("sources", [])),
        ])
    return buf.getvalue()


def export_universities_xlsx_bytes(data: dict[str, Any]) -> bytes:
    """Create a formula-backed Excel workbook (.xlsx) for the 25 Indian private universities."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Rankings & Scores"

    header_fill = PatternFill(start_color="14181F", end_color="14181F", fill_type="solid")
    header_font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    sub_fill = PatternFill(start_color="F0EDE6", end_color="F0EDE6", fill_type="solid")
    bold_font = Font(name="Calibri", size=10, bold=True)

    # Row 1: Title
    ws["A1"] = "25 Indian Private Universities — AI-Enabled Campus Readiness Scorecard"
    ws["A1"].font = Font(name="Calibri", size=14, bold=True, color="14181F")
    ws.merge_cells("A1:P1")

    # Row 2: Weight row for transparent live Excel formulas
    ws["A2"] = "Criterion Weights →"
    ws["A2"].font = bold_font
    ws["A2"].fill = sub_fill
    ws.merge_cells("A2:E2")
    weight_keys = list(SCORING_WEIGHTS.keys())
    for idx, k in enumerate(weight_keys):
        col = 6 + idx
        cell = ws.cell(row=2, column=col, value=SCORING_WEIGHTS[k]["weight"])
        cell.font = bold_font
        cell.fill = sub_fill
        cell.alignment = Alignment(horizontal="center")

    headers = [
        "Rank", "University Name", "Category", "State", "City",
        "AI/DS (0-5)", "Digital Infra (0-5)", "Research (0-5)",
        "Industry (0-5)", "Scale (0-5)", "Governance (0-5)",
        "Weighted Score (/100)", "Evidence (%)", "UGC / Eligibility", "Website", "Primary Source URL"
    ]
    for col_idx, h in enumerate(headers, start=1):
        c = ws.cell(row=3, column=col_idx, value=h)
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="center" if col_idx in (1, 6, 7, 8, 9, 10, 11, 12, 13) else "left", wrap_text=True)

    for i, u in enumerate(data.get("universities", []), start=4):
        r = u.get("ratings", {})
        ws.cell(row=i, column=1, value=u.get("rank")).alignment = Alignment(horizontal="center")
        ws.cell(row=i, column=2, value=u.get("name"))
        ws.cell(row=i, column=3, value=u.get("category"))
        ws.cell(row=i, column=4, value=u.get("state"))
        ws.cell(row=i, column=5, value=u.get("city"))
        for k_idx, k in enumerate(weight_keys):
            c = ws.cell(row=i, column=6 + k_idx, value=float(r.get(k, 0)))
            c.alignment = Alignment(horizontal="center")
        # Live formula calculating weighted 100-point score from row 2 weights
        formula = (
            f"=(F{i}/5)*$F$2 + (G{i}/5)*$G$2 + (H{i}/5)*$H$2 + "
            f"(I{i}/5)*$I$2 + (J{i}/5)*$J$2 + (K{i}/5)*$K$2"
        )
        score_cell = ws.cell(row=i, column=12, value=formula)
        score_cell.number_format = "0.00"
        score_cell.font = bold_font
        score_cell.alignment = Alignment(horizontal="center")

        ev_cell = ws.cell(row=i, column=13, value=float(u.get("evidence_completeness_pct", 0)))
        ev_cell.number_format = "0.0"
        ev_cell.alignment = Alignment(horizontal="center")

        ws.cell(row=i, column=14, value=u.get("eligibility_evidence", ""))
        ws.cell(row=i, column=15, value=u.get("website", ""))
        sources = u.get("sources", [])
        ws.cell(row=i, column=16, value=sources[0]["url"] if sources else "")

    widths = [6, 36, 18, 16, 14, 12, 13, 12, 12, 11, 13, 18, 12, 26, 28, 38]
    for idx, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = w
    ws.freeze_panes = "C4"

    # Sheet 2: Rubric & Methodology
    ws2 = wb.create_sheet("Methodology & Weights")
    ws2["A1"] = "Weighted 100-Point Scoring Rubric (0–5 Scale per Criterion)"
    ws2["A1"].font = Font(name="Calibri", size=13, bold=True)
    ws2.append(["Criterion", "Weight (%)", "Description", "Formula"])
    for c_idx in range(1, 5):
        cell = ws2.cell(row=2, column=c_idx)
        cell.fill = header_fill
        cell.font = header_font
    for key, meta in SCORING_WEIGHTS.items():
        ws2.append([meta["label"], meta["weight"], meta["description"], f"(Rating / 5) * {meta['weight']}"])
    ws2.append(["TOTAL", "=SUM(B3:B8)", "All six criteria sum strictly to 100 points.", ""])
    ws2.cell(row=9, column=1).font = bold_font
    ws2.cell(row=9, column=2).font = bold_font
    ws2.column_dimensions["A"].width = 48
    ws2.column_dimensions["B"].width = 14
    ws2.column_dimensions["C"].width = 64
    ws2.column_dimensions["D"].width = 22

    # Sheet 3: Source Register
    ws3 = wb.create_sheet("Source Register")
    ws3.append(["Rank", "University Name", "Source Title", "Source URL", "Access Date"])
    for c_idx in range(1, 6):
        cell = ws3.cell(row=1, column=c_idx)
        cell.fill = header_fill
        cell.font = header_font
    for u in data.get("universities", []):
        for s in u.get("sources", []):
            ws3.append([u.get("rank"), u.get("name"), s.get("title", ""), s.get("url", ""), s.get("accessed", "")])
    for idx, w in enumerate([6, 36, 40, 56, 14], start=1):
        ws3.column_dimensions[get_column_letter(idx)].width = w

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def export_eval_csv(results: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "question_id", "category", "question", "expected_answer", "expected_pages",
        "generated_answer", "abstained", "grounding_status", "retrieved_pages",
        "recall_at_k", "citation_valid", "correctness_score", "unsupported_claim",
        "latency_ms", "memory_rss_mb", "needs_human_review", "notes",
    ])
    for r in results:
        writer.writerow([
            r.get("question_id"), r.get("category"), r.get("question"), r.get("expected_answer"),
            json.dumps(r.get("expected_pages", [])), r.get("generated_answer"),
            r.get("abstained"), r.get("grounding_status"),
            json.dumps(r.get("retrieved_pages", [])), r.get("recall_at_k"),
            r.get("citation_valid"), r.get("correctness_score"), r.get("unsupported_claim"),
            r.get("latency_ms"), r.get("memory_rss_mb"), r.get("needs_human_review"), r.get("notes", ""),
        ])
    return buf.getvalue()
