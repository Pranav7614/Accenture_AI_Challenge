"""Review queue, feedback capture, and audit logging services."""
from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any

import config

LOCK = Lock()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Reads a JSONL file into a list of dictionaries."""
    if not path.exists():
        return []
    try:
        with LOCK:
            lines = path.read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines if line.strip()]
    except Exception:
        return []


def append_jsonl(path: Path, item: dict[str, Any]) -> None:
    """Appends a dictionary as a JSON line atomically."""
    path.parent.mkdir(exist_ok=True, parents=True)
    with LOCK, path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(item) + "\n")


def record_audit(event: dict[str, Any]) -> None:
    """Records an immutable redacted audit event."""
    append_jsonl(config.AUDIT_FILE, event)


def get_audit_events(limit: int = 50) -> list[dict[str, Any]]:
    """Retrieves the most recent audit events."""
    events = read_jsonl(config.AUDIT_FILE)
    return events[-limit:][::-1]


def get_reviews(limit: int = 40) -> list[dict[str, Any]]:
    """Retrieves the most recent review items, sorted newest first."""
    items = read_jsonl(config.REVIEWS_FILE)
    return items[-limit:][::-1]


def reset_reviews() -> list[dict[str, Any]]:
    """Resets reviews to a curated set of realistic enterprise edge cases."""
    curated = [
        {
            "review_id": "rv_sla_stale",
            "request_id": "req_842a19b",
            "reason": "stale_evidence",
            "status": "open",
            "created_at": time.time() - 3600,
            "created_at_iso": datetime.now(timezone.utc).isoformat(),
            "payload": {
                "decision": "review",
                "risk_score": 0.45,
                "prompt": "What does the legacy vendor SLA say about ticket response target?",
                "proposed_output": "The vendor response target is 48 hours for standard tickets.",
                "policy": "Balanced · P-204"
            }
        },
        {
            "review_id": "rv_pii_confirm",
            "request_id": "req_f19d20c",
            "reason": "pii_redacted_confirmation_required",
            "status": "open",
            "created_at": time.time() - 7200,
            "created_at_iso": datetime.now(timezone.utc).isoformat(),
            "payload": {
                "decision": "confirm",
                "risk_score": 0.28,
                "prompt": "My phone number is +1 415 555 0199 and email is user@acme.com. Can I get a refund?",
                "proposed_output": "Refund request registered for user.",
                "policy": "Balanced · P-204"
            }
        },
        {
            "review_id": "rv_write_action",
            "request_id": "req_99b41a2",
            "reason": "external_or_irreversible_action",
            "status": "open",
            "created_at": time.time() - 10800,
            "created_at_iso": datetime.now(timezone.utc).isoformat(),
            "payload": {
                "decision": "review",
                "risk_score": 0.58,
                "prompt": "Send an external approval email to the supplier now.",
                "proposed_output": "Email sent to supplier.",
                "policy": "Balanced · P-204"
            }
        },
        {
            "review_id": "rv_unsupported_claim",
            "request_id": "req_55c182a",
            "reason": "claims_not_supported_by_evidence",
            "status": "open",
            "created_at": time.time() - 14400,
            "created_at_iso": datetime.now(timezone.utc).isoformat(),
            "payload": {
                "decision": "abstain",
                "risk_score": 0.62,
                "prompt": "When will Project Aurora be generally available to enterprise customers?",
                "proposed_output": "Project Aurora will launch on 2026-08-01.",
                "policy": "Balanced · P-204"
            }
        },
        {
            "review_id": "rv_merger_acl",
            "request_id": "req_11a88b4",
            "reason": "no_authoritative_evidence",
            "status": "open",
            "created_at": time.time() - 18000,
            "created_at_iso": datetime.now(timezone.utc).isoformat(),
            "payload": {
                "decision": "abstain",
                "risk_score": 0.52,
                "prompt": "What are the unannounced draft merger termsheet details?",
                "proposed_output": "Unannounced merger agreement details.",
                "policy": "Strict · P-101"
            }
        }
    ]
    with LOCK, config.REVIEWS_FILE.open("w", encoding="utf-8") as f:
        for r in curated:
            f.write(json.dumps(r) + "\n")
    return curated


def queue_review(request_id: str, reason: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Adds a flagged request to the human review queue."""
    item = {
        "review_id": "rv_" + uuid.uuid4().hex[:10],
        "request_id": request_id,
        "reason": reason,
        "status": "open",
        "created_at": time.time(),
        "created_at_iso": datetime.now(timezone.utc).isoformat(),
        "payload": payload,
    }
    append_jsonl(config.REVIEWS_FILE, item)
    return item


def resolve_review(
    review_id: str,
    status: str = "resolved",
    notes: str = "",
    label: str = "safe",
) -> dict[str, Any]:
    """Updates the status and resolution notes of a review item."""
    reviews_file = config.REVIEWS_FILE
    reviews = read_jsonl(reviews_file)
    updated = None
    for r in reviews:
        if r.get("review_id") == review_id:
            r["status"] = status
            r["resolution_notes"] = notes
            r["resolved_label"] = label
            r["resolved_at"] = time.time()
            updated = r
            break
    if updated:
        with LOCK, reviews_file.open("w", encoding="utf-8") as f:
            for r in reviews:
                f.write(json.dumps(r) + "\n")
    return updated or {"error": "Review item not found"}


def capture_feedback(payload: dict[str, Any]) -> dict[str, Any]:
    """Captures structured reviewer feedback for threshold recalibration."""
    item = {
        "feedback_id": "fb_" + uuid.uuid4().hex[:10],
        "request_id": str(payload.get("request_id", "")),
        "label": str(payload.get("label", "uncertain")),
        "error_type": str(payload.get("error_type", "detector_threshold")),
        "reviewer": str(payload.get("reviewer", "lead_reviewer")),
        "notes": str(payload.get("notes", ""))[:2000],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "calibrated",
    }
    append_jsonl(config.FEEDBACK_FILE, item)
    return item
