"""Shared deterministic text and result helpers for ATS components."""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

ENGLISH_STOP_WORDS = {
    "a", "about", "above", "across", "after", "again", "all", "am", "an", "and", "any", "are",
    "as", "at", "be", "because", "been", "before", "being", "below", "between", "both",
    "but", "by", "can", "could", "did", "do", "does", "down", "during", "each", "few",
    "for", "from", "further", "had", "has", "have", "he", "her", "here", "hers", "him",
    "his", "how", "i", "if", "in", "into", "is", "it", "its", "may", "me", "might",
    "more", "most", "must", "my", "no", "nor", "not", "of", "off", "on", "once",
    "only", "or", "other", "our", "ours", "out", "over", "own", "same", "shall", "she",
    "should", "so", "some", "such", "than", "that", "the", "their", "theirs", "them",
    "then", "there", "these", "they", "this", "those", "through", "to", "too", "under",
    "up", "us", "using", "very", "was", "we", "were", "what", "when", "where", "which", "while",
    "who", "whom", "why", "will", "with", "would", "you", "your", "yours",
}

GENERIC_KEYWORD_WORDS = {
    "ability", "achieve", "brilliant", "candidate", "candidates", "company", "companies", "duties",
    "excellent", "experience", "great", "growth", "help", "ideal", "include", "included",
    "includes", "including", "job", "join", "looking", "opportunity", "organization",
    "organizations", "organisation", "organisations", "passionate", "position", "preferred",
    "rapid", "required", "responsibilities", "responsibility", "role", "seeking", "strong",
    "successful", "talented", "team", "work", "working", "year", "years",
}

STOP_WORDS = ENGLISH_STOP_WORDS | GENERIC_KEYWORD_WORDS


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9+#./ -]", " ", text.lower())).strip()


def contains_term(text: str, term: str) -> bool:
    normalized_text = normalize(text)
    normalized_term = normalize(term)
    return bool(re.search(r"(?<![a-z0-9+#])" + re.escape(normalized_term) + r"(?![a-z0-9+#])", normalized_text))


def component(score: float, weight: float, explanation: str, evidence: dict, missing: list[str] | None = None) -> dict:
    return {
        "score": round(max(0.0, min(100.0, score)), 2),
        "maximum_score": 100.0,
        "weight": weight,
        "explanation": explanation,
        "evidence": evidence,
        "missing_requirements": missing or [],
    }


def unique_terms(text: str) -> list[str]:
    candidates = re.findall(r"[a-z][a-z0-9+#.-]{2,}", normalize(text))
    return filter_keyword_terms(candidates)


def filter_keyword_terms(values: Iterable[Any]) -> list[str]:
    """Normalize, de-duplicate, and remove low-signal keyword terms."""
    filtered: list[str] = []
    seen: set[str] = set()
    for value in values:
        if not isinstance(value, str):
            continue
        term = normalize(value).strip(" .-")
        if not term or term in seen:
            continue
        words = re.findall(r"[a-z][a-z0-9+#.-]*", term)
        if not words or all(word in STOP_WORDS for word in words):
            continue
        seen.add(term)
        filtered.append(term)
    return filtered
