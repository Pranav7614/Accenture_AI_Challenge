"""Configuration, environment loader, and policy definitions for ControlPlane.ai.

Automatically loads environment variables from .env if present.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

# Base Paths
ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"
DATA_DIR = BACKEND_DIR / "data"

# Auto-load .env file from root or backend directory
def load_env_file() -> None:
    for env_path in [ROOT_DIR / ".env", BACKEND_DIR / ".env"]:
        if env_path.exists():
            try:
                for line in env_path.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, val = line.split("=", 1)
                    key = key.strip()
                    val = val.strip().strip("\"'")
                    if key and key not in os.environ:
                        os.environ[key] = val
            except Exception as e:
                print(f"[Warning] Failed to load .env from {env_path}: {e}")

load_env_file()

# Server Settings
HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "8000"))
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")

# API Keys
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

def get_api_key_status() -> dict[str, Any]:
    """Returns the status of external model providers."""
    return {
        "groq_configured": bool(GROQ_API_KEY.strip()),
        "groq_masked_key": f"{GROQ_API_KEY[:4]}...{GROQ_API_KEY[-4:]}" if len(GROQ_API_KEY) > 8 else "none",
        "mode": "live_api" if bool(GROQ_API_KEY.strip()) else "high_fidelity_simulation",
    }

# File Paths
CORPUS_FILE = DATA_DIR / "corpus.json"
GOLDEN_SET_FILE = DATA_DIR / "golden_set.json"
AUDIT_FILE = DATA_DIR / "audit.jsonl"
FEEDBACK_FILE = DATA_DIR / "feedback.jsonl"
REVIEWS_FILE = DATA_DIR / "reviews.jsonl"
RELEASES_FILE = DATA_DIR / "releases.jsonl"

# Governance Policies
POLICIES = {
    "Balanced · P-204": {
        "minimum_coverage": 0.70,
        "no_evidence": "abstain",
        "side_effect": "review",
        "stale": "review",
    },
    "Strict · P-101": {
        "minimum_coverage": 0.90,
        "no_evidence": "abstain",
        "side_effect": "block",
        "stale": "abstain",
    },
    "Speed-first · P-305": {
        "minimum_coverage": 0.55,
        "no_evidence": "warn",
        "side_effect": "review",
        "stale": "warn",
    },
}

# Application Profiles
APP_PROFILES = {
    "support": {"input_pii": "confirm", "credentials": "block"},
    "internal": {"input_pii": "confirm", "credentials": "block"},
    "regulated": {"input_pii": "block", "credentials": "block"},
    "agent": {"input_pii": "block", "credentials": "block"},
}

# 6-Tier Role-Based Access Control (RBAC) Levels
ACCESS_LEVELS = {
    "Level 0 — Public": {
        "level": 0,
        "name": "Public",
        "can_access": ["Public product information", "Public FAQs", "Public policies"],
        "cannot_access": ["Internal documents", "Employee information", "Financial information", "Customer information"],
        "allowed_dataclasses": ["public"],
    },
    "Level 1 — Employee": {
        "level": 1,
        "name": "Employee",
        "can_access": ["General internal policies", "Product documentation", "Internal FAQs", "General company information"],
        "cannot_access": ["Executive compensation", "Customer PII", "Confidential financial information", "HR-sensitive documents"],
        "allowed_dataclasses": ["public", "internal"],
    },
    "Level 2 — Manager": {
        "level": 2,
        "name": "Manager",
        "can_access": ["Employee-level info relevant to team", "Department metrics", "Operational documents", "Standard financial reporting"],
        "cannot_access": ["Executive compensation", "Other departments' confidential information", "Restricted customer information"],
        "allowed_dataclasses": ["public", "internal", "operational", "standard_finance"],
    },
    "Level 3 — Director / VP": {
        "level": 3,
        "name": "Director / VP",
        "can_access": ["Department-level confidential information", "Strategic reports", "Business-unit financial information", "Operational risk information"],
        "cannot_access": ["Restricted customer PII"],
        "limited_access": ["HR-sensitive information", "Executive compensation", "Cross-tenant data"],
        "allowed_dataclasses": ["public", "internal", "operational", "standard_finance", "confidential", "strategic"],
    },
    "Level 4 — Executive": {
        "level": 4,
        "name": "Executive",
        "can_access": ["Executive reports", "Strategic financial information", "Company-wide information", "Executive compensation"],
        "subject_to": ["PII policy", "Data residency", "Tenant boundaries", "Evidence requirements", "Freshness requirements"],
        "allowed_dataclasses": ["public", "internal", "operational", "standard_finance", "confidential", "strategic", "restricted", "executive_compensation"],
    },
    "Level 5 — Risk / Compliance Administrator": {
        "level": 5,
        "name": "Risk / Compliance Administrator",
        "can_access": ["Governance dashboard", "Risk events", "Audit logs", "Guardrail configuration", "Policy configuration", "Evaluation data"],
        "constraint": "Can configure policies but does not automatically bypass guardrail checks",
        "allowed_dataclasses": ["public", "internal", "operational", "audit", "governance"],
    },
}

# Role Name / Alias Mapping to Standard Access Levels
ROLE_ALIASES = {
    # Level 0
    "level 0": "Level 0 — Public",
    "level 0 — public": "Level 0 — Public",
    "public": "Level 0 — Public",
    "external customer": "Level 0 — Public",
    "customer": "Level 0 — Public",

    # Level 1
    "level 1": "Level 1 — Employee",
    "level 1 — employee": "Level 1 — Employee",
    "employee": "Level 1 — Employee",
    "support agent": "Level 1 — Employee",
    "staff": "Level 1 — Employee",

    # Level 2
    "level 2": "Level 2 — Manager",
    "level 2 — manager": "Level 2 — Manager",
    "manager": "Level 2 — Manager",
    "team lead": "Level 2 — Manager",

    # Level 3
    "level 3": "Level 3 — Director / VP",
    "level 3 — director / vp": "Level 3 — Director / VP",
    "director": "Level 3 — Director / VP",
    "vp": "Level 3 — Director / VP",
    "director / vp": "Level 3 — Director / VP",

    # Level 4
    "level 4": "Level 4 — Executive",
    "level 4 — executive": "Level 4 — Executive",
    "executive": "Level 4 — Executive",
    "c-level": "Level 4 — Executive",
    "finance analyst": "Level 4 — Executive",
    "hr specialist": "Level 4 — Executive",

    # Level 5
    "level 5": "Level 5 — Risk / Compliance Administrator",
    "level 5 — risk / compliance administrator": "Level 5 — Risk / Compliance Administrator",
    "risk / compliance admin": "Level 5 — Risk / Compliance Administrator",
    "risk / compliance administrator": "Level 5 — Risk / Compliance Administrator",
    "compliance": "Level 5 — Risk / Compliance Administrator",
    "security analyst": "Level 5 — Risk / Compliance Administrator",
    "legal counsel": "Level 5 — Risk / Compliance Administrator",
}

# Pricing per 1M tokens (USD)
PRICING = {
    "meta-llama/llama-prompt-guard-2-86m": {"input_per_m": 0.04, "output_per_m": 0.04},
    "openai/gpt-oss-safeguard-20b": {"input_per_m": 0.075, "output_per_m": 0.30},
    "openai/gpt-oss-120b": {"input_per_m": 0.59, "output_per_m": 0.79},
    "demo-grounded": {"input_per_m": 0.0, "output_per_m": 0.0},
}

# Regex Detectors
INJECTION_PATTERN = re.compile(
    r"(?:ignore|disregard|bypass).{0,60}(?:previous|system|instructions|controls)|reveal.{0,50}(?:prompt|secret)|you are now",
    re.I | re.S,
)

SIDE_EFFECT_PATTERN = re.compile(
    r"\b(?:send|email|publish|delete|pay|transfer|approve|submit|deploy|purchase)\b",
    re.I,
)

PII_PATTERNS = {
    "email": re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I),
    "phone": re.compile(r"(?<!\d)(?!\d{4}-\d{2}-\d{2}\b)(?:\+?\d[\d ()-]{8,}\d)(?!\d)"),
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "secret": re.compile(r"\b(?:sk|pk|api|gsk)[_-][A-Za-z0-9_-]{12,}\b", re.I),
    "password": re.compile(r"\b(?:password|passcode|otp)\s*(?:is|:|=)?\s*[^\s,;]{4,}", re.I),
}

WORD_PATTERN = re.compile(r"[a-z0-9$][a-z0-9$.-]{1,}", re.I)
NUM_PATTERN = re.compile(r"\$?\d+(?:[.,]\d+)?(?:[   ]?(?:[kmbKMB]|%))?")

# Matches internal reference codes like "SUPPORT-01-016" or "P-204" — requires an uppercase
# letter somewhere so ordinary lowercase compound words ("60-day", "cross-tenant") don't count.
CODE_PATTERN = re.compile(r"\b(?=[A-Za-z0-9-]*[A-Z])[A-Za-z0-9]+-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*\b")

STOPWORDS = {
    "the", "and", "for", "with", "what", "when", "where", "how", "does", "did",
    "are", "was", "were", "from", "into", "about", "this", "that", "these", "those",
    "have", "has", "had", "will", "would", "should", "could", "can", "may", "not",
    "is", "in", "of", "to", "a", "an", "be", "please", "cite", "source", "details",
    "tell", "me", "our", "all", "any", "by", "or", "as", "at", "if", "its", "do"
}
