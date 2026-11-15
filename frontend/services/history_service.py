"""History aggregation and persisted-analysis normalization."""

from __future__ import annotations

from typing import Any

from backend.app.scoring.common import filter_keyword_terms
from frontend.api_client import ApiClient


def dashboard_history(client: ApiClient, token: str | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        batch = client.history(token, limit=100, offset=offset).get("analyses", [])
        if not isinstance(batch, list):
            break
        rows.extend(item for item in batch if isinstance(item, dict))
        if len(batch) < 100:
            break
        offset += 100
    return rows


def dashboard_metrics(rows: list[dict[str, Any]]) -> dict[str, float | int | None]:
    scores = [float(row["overall_score"]) for row in rows if isinstance(row.get("overall_score"), (int, float))]
    return {
        "count": len(rows),
        "average": sum(scores) / len(scores) if scores else None,
        "latest": float(rows[0]["overall_score"]) if rows and isinstance(rows[0].get("overall_score"), (int, float)) else None,
        "best": max(scores) if scores else None,
    }


def history_analysis(record: dict[str, Any]) -> dict[str, Any]:
    components = record.get("component_scores", {})
    if not isinstance(components, dict):
        components = {}
    semantic = components.get("semantic_similarity", {})
    semantic_evidence = semantic.get("evidence", {}) if isinstance(semantic, dict) else {}
    matches = semantic_evidence.get("matches", []) if isinstance(semantic_evidence, dict) else []
    relevant_evidence = matches if isinstance(matches, list) else []
    improvement_areas: list[dict[str, Any]] = []
    for name, item in components.items():
        if not isinstance(item, dict):
            continue
        score = item.get("score")
        if not isinstance(score, (int, float)) or score >= 70:
            continue
        missing = item.get("missing_requirements", [])
        normalized_missing = missing if isinstance(missing, list) else []
        if name == "keywords":
            normalized_missing = filter_keyword_terms(normalized_missing)
        improvement_areas.append({"component": name, "missing_requirements": normalized_missing})
    matched_keywords = record.get("matched_keywords", [])
    missing_keywords = record.get("missing_keywords", [])
    return {
        "overall_ats_score": record.get("overall_score"),
        "maximum_score": 100.0,
        "methodology_version": "deterministic-ats-v1",
        "disclaimer": "This deterministic ATS indicator is not a hiring probability or a guarantee of selection.",
        "components": components,
        "matched_skills": record.get("matched_skills", []),
        "missing_skills": record.get("missing_skills", []),
        "matched_keywords": filter_keyword_terms(matched_keywords if isinstance(matched_keywords, list) else []),
        "missing_keywords": filter_keyword_terms(missing_keywords if isinstance(missing_keywords, list) else []),
        "relevant_resume_evidence": relevant_evidence,
        "areas_needing_improvement": improvement_areas,
    }
