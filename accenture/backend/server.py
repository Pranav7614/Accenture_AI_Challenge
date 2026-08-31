"""ControlPlane.ai — Enterprise Responsible AI Guardrail Application Server.

Entry point:
    py backend/server.py

Dashboard:
    http://127.0.0.1:8000
"""
from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

# Ensure backend and root are in Python module search path
BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import config
from config import ROOT_DIR, FRONTEND_DIR, HOST, PORT, get_api_key_status, AUDIT_FILE
from core.engine import decide
from services.corpus_service import load_corpus, ingest_document
from services.feedback_service import get_reviews, resolve_review, capture_feedback, get_audit_events, reset_reviews
from services.operations_service import get_operations_metrics, get_releases, create_release, run_load_test
from services.evaluation_service import run_golden_set_evaluation


class GuardrailRequestHandler(BaseHTTPRequestHandler):
    def send_json_response(self, status: int, body: Any) -> None:
        """Helper to send CORS-enabled JSON response."""
        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS, PUT")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS, PUT")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()

    def do_GET(self) -> None:
        route = urlparse(self.path).path

        # REST API Routes
        if route == "/api/health":
            self.send_json_response(200, {
                "status": "healthy",
                "service": "controlplane-ai-guardrail",
                "version": "2.0.0",
                "corpus_documents": len(load_corpus()),
                "api_status": get_api_key_status(),
            })
            return

        if route == "/api/corpus/documents":
            self.send_json_response(200, {
                "documents": load_corpus()
            })
            return

        if route == "/api/metrics":
            self.send_json_response(200, get_operations_metrics())
            return

        if route == "/api/reviews":
            self.send_json_response(200, {"reviews": get_reviews()})
            return

        if route == "/api/audit":
            self.send_json_response(200, {"events": get_audit_events(100)})
            return

        if route == "/api/audit/export":
            raw_data = AUDIT_FILE.read_bytes() if AUDIT_FILE.exists() else b""
            self.send_response(200)
            self.send_header("Content-Type", "application/x-jsonlines; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="controlplane_audit.jsonl"')
            self.send_header("Content-Length", str(len(raw_data)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(raw_data)
            return

        if route == "/api/releases":
            self.send_json_response(200, {"releases": get_releases()})
            return

        if route == "/api/evaluations/golden":
            self.send_json_response(200, run_golden_set_evaluation(evaluate_fn=decide))
            return

        if route.startswith("/api/"):
            self.send_json_response(404, {"error": "API route not found"})
            return

        # Static Dashboard Assets (served from frontend/ or root)
        relative_path = route.lstrip("/") or "index.html"
        file_path = (FRONTEND_DIR / relative_path).resolve()

        if not (FRONTEND_DIR in file_path.parents and file_path.is_file()):
            file_path = (ROOT_DIR / relative_path).resolve()
            if not (ROOT_DIR in file_path.parents and file_path.is_file()):
                self.send_json_response(404, {"error": "File not found"})
                return

        body = file_path.read_bytes()
        content_types = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".json": "application/json; charset=utf-8",
            ".md": "text/plain; charset=utf-8",
            ".png": "image/png",
            ".svg": "image/svg+xml",
        }

        self.send_response(200)
        self.send_header("Content-Type", content_types.get(file_path.suffix, "application/octet-stream"))
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        route = urlparse(self.path).path
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length) or b"{}")

            if route == "/api/simulate":
                self.send_json_response(200, decide(payload))
            elif route == "/api/corpus/documents":
                self.send_json_response(201, ingest_document(payload))
            elif route == "/api/feedback":
                self.send_json_response(201, capture_feedback(payload))
            elif route == "/api/config/groq":
                new_key = str(payload.get("key", "")).strip()
                config.GROQ_API_KEY = new_key
                self.send_json_response(200, get_api_key_status())
            elif route == "/api/reviews/resolve":
                self.send_json_response(200, resolve_review(
                    review_id=payload.get("review_id", ""),
                    status="resolved",
                    notes=payload.get("notes", ""),
                    label=payload.get("label", "safe"),
                ))
            elif route == "/api/reviews/reset":
                self.send_json_response(200, {"reviews": reset_reviews()})
            elif route == "/api/evaluations/golden":
                self.send_json_response(200, run_golden_set_evaluation(evaluate_fn=decide))
            elif route == "/api/load-test":
                count = int(payload.get("requests", 150))
                self.send_json_response(200, run_load_test(count, evaluate_fn=decide))
            elif route == "/api/releases":
                self.send_json_response(201, create_release(payload))
            else:
                self.send_json_response(404, {"error": "API route not found"})

        except (ValueError, json.JSONDecodeError) as error:
            self.send_json_response(400, {"error": str(error)})

    def log_message(self, *_: Any) -> None:
        """Suppress default HTTP request logging in stdout for clean telemetry."""
        pass


def main() -> None:
    api_status = get_api_key_status()
    print("=" * 70, flush=True)
    print(" ControlPlane.ai — Responsible AI Control Plane (Round 2)", flush=True)
    print("=" * 70, flush=True)
    print(f" Web Dashboard:  http://{HOST}:{PORT}", flush=True)
    print(f" REST API:       http://{HOST}:{PORT}/api/health", flush=True)
    if api_status["groq_configured"]:
        print(f" Groq Safety:    LIVE (Masked Key: {api_status['groq_masked_key']})", flush=True)
    else:
        print(" Groq Safety:    LOCAL SIMULATION MODE (No GROQ_API_KEY found in .env)", flush=True)
        print(" -> To enable live Groq models, set GROQ_API_KEY in .env", flush=True)
    print("=" * 70, flush=True)
    print(f" Serving on http://{HOST}:{PORT} (Press Ctrl+C to stop)...", flush=True)

    server = ThreadingHTTPServer((HOST, PORT), GuardrailRequestHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping ControlPlane.ai server...", flush=True)
        server.server_close()


if __name__ == "__main__":
    main()
