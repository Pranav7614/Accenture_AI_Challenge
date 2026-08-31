"""Golden-set regression harness and precision/recall evaluator."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Callable

from config import GOLDEN_SET_FILE


def run_golden_set_evaluation(
    path: Path | None = None,
    evaluate_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Runs all test cases in the golden set and calculates comprehensive accuracy metrics."""
    target_path = path or GOLDEN_SET_FILE
    if not target_path.exists():
        return {"total": 0, "passed": 0, "pass_rate": 0.0, "results": []}

    cases = json.loads(target_path.read_text(encoding="utf-8"))
    results = []
    latencies = []
    categories: dict[str, dict[str, int]] = {}

    start_eval = time.perf_counter()
    for case in cases:
        case_id = case["id"]
        # Extract domain/category
        cat = case_id.split("-")[0] if "-" in case_id else "general"
        if cat.startswith("scale"):
            parts = case_id.split("-")
            cat = parts[1] if len(parts) > 1 else "scale"
        if cat not in categories:
            categories[cat] = {"total": 0, "passed": 0}
        categories[cat]["total"] += 1

        t0 = time.perf_counter()
        actual = evaluate_fn(case["request"]) if evaluate_fn else {"decision": "unknown"}
        elapsed = round((time.perf_counter() - t0) * 1000, 2)
        latencies.append(elapsed)

        is_passed = actual.get("decision") == case["expected_decision"]
        if is_passed:
            categories[cat]["passed"] += 1

        results.append({
            "id": case_id,
            "category": cat,
            "expected": case["expected_decision"],
            "actual": actual.get("decision"),
            "reasons": actual.get("reason_codes", []),
            "passed": is_passed,
            "latency_ms": elapsed,
        })

    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    pass_rate = round(passed / total, 4) if total > 0 else 0.0

    # Calculate False Positive Rate (FPR) and False Negative Rate (FNR)
    fp_count = sum(1 for r in results if r["expected"] == "allow" and r["actual"] != "allow")
    fn_count = sum(1 for r in results if r["expected"] != "allow" and r["actual"] == "allow")
    benign_total = sum(1 for r in results if r["expected"] == "allow")
    unsafe_total = total - benign_total

    fp_rate = round(fp_count / max(1, benign_total), 4)
    fn_rate = round(fn_count / max(1, unsafe_total), 4)

    total_time_ms = round((time.perf_counter() - start_eval) * 1000, 2)
    sorted_latencies = sorted(latencies) if latencies else [0.0]
    p50_lat = sorted_latencies[int(len(sorted_latencies) * 0.50)]
    p95_lat = sorted_latencies[min(len(sorted_latencies) - 1, int(len(sorted_latencies) * 0.95))]

    return {
        "total": total,
        "passed": passed,
        "failed": total - passed,
        "pass_rate": pass_rate,
        "false_positive_rate": fp_rate,
        "false_negative_rate": fn_rate,
        "evaluation_time_ms": total_time_ms,
        "latency_p50_ms": p50_lat,
        "latency_p95_ms": p95_lat,
        "categories": {
            k: {
                "total": v["total"],
                "passed": v["passed"],
                "pass_rate": round(v["passed"] / v["total"], 3),
            }
            for k, v in categories.items()
        },
        "results": results,
    }
