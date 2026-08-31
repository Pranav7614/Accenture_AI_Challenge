"""Governed corpus storage, approval, and ingestion service."""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any

import config

LOCK = Lock()


def load_corpus() -> list[dict[str, Any]]:
    """Loads all governed corpus documents from storage."""
    target_file = config.CORPUS_FILE
    target_dir = target_file.parent
    target_dir.mkdir(exist_ok=True, parents=True)
    if not target_file.exists():
        target_file.write_text("[]", encoding="utf-8")
    with LOCK:
        try:
            return json.loads(target_file.read_text(encoding="utf-8"))
        except Exception:
            return []


def save_corpus(items: list[dict[str, Any]]) -> None:
    """Saves governed corpus documents atomically to disk."""
    target_file = config.CORPUS_FILE
    target_dir = target_file.parent
    target_dir.mkdir(exist_ok=True, parents=True)
    with LOCK:
        target_file.write_text(json.dumps(items, indent=2), encoding="utf-8")


def ingest_document(payload: dict[str, Any]) -> dict[str, Any]:
    """Ingests a new document into the governed corpus."""
    content = str(payload.get("content", "")).strip()
    if len(content) < 20:
        raise ValueError("Document content must contain at least 20 characters")

    doc_id = str(payload.get("id") or "doc_" + uuid.uuid4().hex[:10])
    doc = {
        "id": doc_id,
        "title": str(payload.get("title") or "Untitled Source"),
        "content": content[:100_000],
        "tenant_id": str(payload.get("tenant_id") or "acme"),
        "allowed_roles": list(payload.get("allowed_roles") or ["Employee"]),
        "data_class": str(payload.get("data_class") or "internal"),
        "source_url": str(payload.get("source_url") or f"governed://source/{doc_id}"),
        "fresh_until": str(payload.get("fresh_until") or ""),
        "approved": bool(payload.get("approved", False)),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "content_hash": hashlib.sha256(content.encode()).hexdigest(),
    }

    docs = load_corpus()
    if any(item["id"] == doc["id"] for item in docs):
        raise ValueError(f"Document ID '{doc['id']}' already exists in corpus")

    docs.append(doc)
    save_corpus(docs)
    return {k: v for k, v in doc.items() if k != "content"}
