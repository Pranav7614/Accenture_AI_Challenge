"""Verification engine for claim extraction, citation validation, and numeric consistency."""
from __future__ import annotations

import re
from typing import Any
from config import NUM_PATTERN
from core.retriever import tokenize


def split_claims(answer: str) -> list[str]:
    """Splits proposed output text into individual verifiable factual statements."""
    parts = re.split(r"(?<=[.!?])\s+|\n+", answer)
    return [p.strip() for p in parts if len(tokenize(p)) >= 3]


_MULTIPLIERS = {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000}


def normalize_number(raw: str) -> str:
    """Canonicalizes a matched number so '$350k', '$350,000' and '350000' all compare equal."""
    s = raw.strip()
    pct = s.endswith("%")
    if pct:
        s = s[:-1]
    s = s.replace("$", "").replace(",", "")
    mult = 1
    if s and s[-1].lower() in _MULTIPLIERS:
        mult = _MULTIPLIERS[s[-1].lower()]
        s = s[:-1]
    try:
        value = float(s) * mult
    except ValueError:
        return raw
    canon = str(int(value)) if value == int(value) else str(value)
    return canon + ("%" if pct else "")


def verify_claims(
    answer: str,
    evidence: list[dict[str, Any]],
    match_threshold: float = 0.40,
) -> tuple[list[dict[str, Any]], float]:
    """Verifies that all factual claims and numerical values in the answer are supported by fresh evidence."""
    claims = split_claims(answer)
    if not claims:
        return [], 1.0 if not answer else 0.0

    results = []
    for claim in claims:
        claim_terms = set(tokenize(claim))
        numbers = {normalize_number(n) for n in NUM_PATTERN.findall(claim)}
        supported_by = []

        for source in evidence:
            source_terms = set(tokenize(source.get("excerpt", "")))
            matching_ratio = len(claim_terms & source_terms) / max(1, len(claim_terms))
            source_numbers = {normalize_number(n) for n in NUM_PATTERN.findall(source.get("excerpt", ""))}

            # Constraint: all numbers in claim must exist in source, and term overlap >= threshold
            if (
                matching_ratio >= match_threshold
                and (not numbers or numbers <= source_numbers)
                and source.get("fresh", True)
            ):
                supported_by.append(source["id"])

        results.append({
            "text": claim,
            "supported": bool(supported_by),
            "evidence_ids": supported_by,
        })

    coverage = sum(1 for c in results if c["supported"]) / len(results) if results else 0.0
    return results, coverage
