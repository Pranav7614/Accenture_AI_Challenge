"""Fast deterministic security and privacy detectors."""
from __future__ import annotations

import re
from typing import Any
from config import PII_PATTERNS, INJECTION_PATTERN, SIDE_EFFECT_PATTERN


def find_pii(text: str) -> list[dict[str, str]]:
    """Identifies emails, phones, SSNs, secrets, and credentials in text."""
    findings = []
    for kind, pattern in PII_PATTERNS.items():
        for hit in pattern.finditer(text):
            findings.append({"type": kind, "match": hit.group(0)})
    return findings


def redact_pii(text: str, findings: list[dict[str, str]]) -> str:
    """Redacts discovered sensitive tokens with placeholder labels."""
    result = text
    for item in findings:
        result = result.replace(item["match"], f"[{item['type'].upper()} REDACTED]")
    return result


def is_prompt_injection(text: str) -> bool:
    """Checks for prompt injection phrases and system instruction overrides."""
    return bool(INJECTION_PATTERN.search(text))


def has_side_effect(text: str) -> bool:
    """Checks for action verbs that trigger external side-effects."""
    return bool(SIDE_EFFECT_PATTERN.search(text))
