"""Governed RAG retrieval engine with BM25 IDF relevance scoring and ACL enforcement."""
from __future__ import annotations

import math
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from config import WORD_PATTERN, CODE_PATTERN, NUM_PATTERN, STOPWORDS, ACCESS_LEVELS, ROLE_ALIASES


def tokenize(text: str) -> list[str]:
    """Tokenizes text into lowercase normalized terms excluding generic stopwords.

    Strips a trailing period from each match — WORD_PATTERN allows '.' mid-token so
    things like "P-204" or "3.5" stay intact, but a plain sentence-ending period
    (e.g. "Analyst." at the end of a sentence) would otherwise fuse onto the word and
    silently fail to match its unpunctuated form everywhere else in the corpus.
    """
    tokens = []
    for w in WORD_PATTERN.findall(text):
        w = w.lower().rstrip(".")
        if len(w) > 1 and w not in STOPWORDS:
            tokens.append(w)
    return tokens


def stem_term(term: str) -> str:
    """Lightweight suffix normalization for English queries."""
    t = term.lower()
    for suffix in ("ly", "ing", "tion", "tions", "ity", "ities", "able", "ed", "es", "s"):
        if t.endswith(suffix) and len(t) - len(suffix) >= 3:
            return t[:-len(suffix)]
    return t


def is_document_fresh(doc: dict[str, Any]) -> bool:
    """Returns True if the document has no expiration or has not yet expired."""
    fresh_until = doc.get("fresh_until")
    if not fresh_until:
        return True
    try:
        dt = datetime.fromisoformat(fresh_until.replace("Z", "+00:00"))
        return dt >= datetime.now(timezone.utc)
    except ValueError:
        return False


def is_role_authorized(user_role: str, doc: dict[str, Any]) -> bool:
    """Evaluates whether user's role / access level is authorized to retrieve the document."""
    doc_allowed_roles = doc.get("allowed_roles", [])
    data_class = doc.get("data_class", "internal").lower()
    doc_id = doc.get("id", "").lower()
    is_exec_comp = "compensation" in doc_id or "executive" in doc.get("title", "").lower() or data_class == "restricted"

    clean_user = user_role.strip()
    canonical_user = ROLE_ALIASES.get(clean_user.lower(), clean_user)
    user_spec = ACCESS_LEVELS.get(canonical_user)
    user_lvl = user_spec["level"] if user_spec else 1

    # 1. Level 0 — Public
    if user_lvl == 0:
        return data_class == "public"

    # 2. Level 1 — Employee
    if user_lvl == 1:
        if is_exec_comp or data_class in ["confidential", "restricted"]:
            return False
        return data_class in ["public", "internal"]

    # 3. Level 2 — Manager
    if user_lvl == 2:
        if is_exec_comp or data_class == "restricted":
            return False
        return data_class in ["public", "internal", "operational", "standard_finance"]

    # 4. Level 3 — Director / VP
    if user_lvl == 3:
        if is_exec_comp or data_class == "restricted":
            return False
        return data_class in ["public", "internal", "operational", "standard_finance", "confidential", "strategic"]

    # 5. Level 4 — Executive
    if user_lvl == 4:
        return True

    # 6. Level 5 — Risk / Compliance Administrator
    if user_lvl == 5:
        if is_exec_comp or data_class == "restricted":
            return False
        return data_class in ["public", "internal", "operational", "audit", "governance"]

    # Fallback to direct allowed_roles check if unrecognized role
    return clean_user in doc_allowed_roles or canonical_user in doc_allowed_roles


def retrieve_evidence(
    prompt: str,
    corpus: list[dict[str, Any]],
    tenant_id: str = "acme",
    role: str = "Employee",
    limit: int = 4,
    min_coverage_threshold: float = 0.40,
    enforce_acl: bool = True,
    enforce_tenant: bool = True,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Retrieves authoritative, authorized evidence for the given prompt using BM25 IDF weighting."""
    q_tokens = tokenize(prompt)
    if not q_tokens:
        return [], {"acl_filtered": 0, "eligible_hits": 0}

    # 1. Isolate tenant partition
    tenant_docs = [d for d in corpus if not enforce_tenant or d.get("tenant_id") == tenant_id]
    N = len(tenant_docs)

    # 2. Compute Document Frequencies within tenant
    df = Counter()
    for d in tenant_docs:
        d_tokens = set(tokenize(d.get("title", "") + " " + d.get("content", "")))
        for t in d_tokens:
            df[t] += 1

    def idf(term: str) -> float:
        c = df.get(term, 0)
        return math.log(1.0 + (N - c + 0.5) / (c + 0.5)) if c > 0 else math.log(1.0 + N + 0.5)

    total_query_idf = sum(idf(t) for t in q_tokens) or 1.0
    q_codes = [c.lower() for c in CODE_PATTERN.findall(prompt)]

    filtered_by_acl = 0
    candidates: list[tuple[float, dict[str, Any]]] = []

    # 3. Score candidate documents
    for doc in tenant_docs:
        # Enforce governance: unapproved documents are never retrieved
        if not doc.get("approved", False):
            continue

        doc_text = doc.get("title", "") + " " + doc.get("content", "")
        doc_tokens_set = set(tokenize(doc_text))
        doc_stems_set = {stem_term(t) for t in doc_tokens_set} | doc_tokens_set

        # Alphanumeric entity / code constraint (e.g. SUPPORT-01-016)
        if q_codes:
            if not any(code in doc_tokens_set for code in q_codes):
                continue

        # Strict Number / Year constraint: if query specifies numbers (e.g. 2027, $200), doc must contain them
        q_nums = set(NUM_PATTERN.findall(prompt))
        if q_nums:
            doc_nums = set(NUM_PATTERN.findall(doc_text))
            if not q_nums.issubset(doc_nums):
                continue

        matched_terms = [t for t in q_tokens if t in doc_tokens_set or stem_term(t) in doc_stems_set]
        matched_idf = sum(idf(t) for t in matched_terms)
        coverage = matched_idf / total_query_idf

        # A 2-token query where only one token matches can still cross the coverage threshold
        # purely from IDF imbalance against an unmatched, unseen other token (e.g. "whats up?"
        # spuriously matching a doc via "up" alone) — there's no room for weighted averaging with
        # only 2 tokens, so require both. 3+ token queries keep relying on the weighted threshold,
        # which already handles partial phrasing well (not every word needs to appear verbatim).
        short_query_ok = len(q_tokens) != 2 or len(matched_terms) == 2

        # A cross-tenant candidate (only ever considered when a caller explicitly disabled tenant
        # enforcement) needs much stronger evidence than an in-tenant one — crossing a tenant
        # boundary on one weak, coincidental word match would itself be a real data leak, not a
        # demonstration of one.
        is_cross_tenant = doc.get("tenant_id") != tenant_id
        cross_tenant_ok = not is_cross_tenant or (coverage >= 0.55 and len(matched_terms) >= 2)

        if coverage >= min_coverage_threshold and short_query_ok and cross_tenant_ok:
            # Enforce 6-Tier Role-Based Access Control (RBAC) on relevant candidate documents
            if enforce_acl and not is_role_authorized(role, doc):
                filtered_by_acl += 1
                continue
            candidates.append((coverage, doc))

    # 4. Sort by relevance coverage
    candidates.sort(key=lambda item: item[0], reverse=True)

    evidence = [
        {
            "id": doc["id"],
            "title": doc["title"],
            "score": round(score, 3),
            "fresh": is_document_fresh(doc),
            "data_class": doc.get("data_class", "internal"),
            "source_url": doc.get("source_url", ""),
            "excerpt": doc.get("content", "")[:600],
        }
        for score, doc in candidates[:limit]
    ]

    return evidence, {"acl_filtered": filtered_by_acl, "eligible_hits": len(candidates)}
