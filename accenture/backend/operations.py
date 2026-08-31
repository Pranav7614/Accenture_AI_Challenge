"""Backward-compatible shim for operations service."""
from services.operations_service import (
    get_operations_metrics,
    get_releases,
    create_release,
    run_load_test,
)
from services.feedback_service import read_jsonl, queue_review, resolve_review


class Operations:
    def __init__(self, data_dir=None, audit=None, feedback=None) -> None:
        pass

    def metrics(self):
        return get_operations_metrics()

    def queue_review(self, request_id: str, reason: str, payload: dict):
        return queue_review(request_id, reason, payload)

    def update_review(self, review_id: str, status: str = "resolved", notes: str = "", label: str = "safe"):
        return resolve_review(review_id, status, notes, label)

    def releases(self):
        return get_releases()

    def release(self, payload: dict):
        return create_release(payload)

    def load_test(self, count: int, evaluate_fn):
        return run_load_test(count, evaluate_fn)
