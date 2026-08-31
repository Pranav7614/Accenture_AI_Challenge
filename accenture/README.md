# ControlPlane.ai — Enterprise Responsible AI Control Plane (Round 2)

ControlPlane.ai is a high-precision, low-latency **Responsible AI control plane** that sits around enterprise LLMs. It prevents hallucinations, unsupported numerical claims, privacy leaks, prompt injection attacks, RBAC violations, multi-turn compounding risks, and unnecessary guardrail overblocking.

---

## 1. Where to Add Your API Key

ControlPlane.ai supports **Groq Cloud API** for:
- **Llama Prompt Guard 86M** (`meta-llama/llama-prompt-guard-2-86m`) — Fast injection pre-checks.
- **GPT-OSS Safeguard 20B** (`openai/gpt-oss-safeguard-20b`) — Selective adjudication of ambiguous/high-risk cases.
- **Llama 3.3 70B** (`llama-3.3-70b-versatile`) — Governed response generation.

### How to configure:
1. Open the [`.env`](file:///.env) file located in the project root:
   ```bash
   GROQ_API_KEY=gsk_your_actual_groq_api_key_here
   ```
2. Save the file.
3. Start or restart the server:
   ```powershell
   py backend/server.py
   ```
4. The server console and dashboard header will confirm:
   `🟢 Groq API: Live (gsk_...`

> **Note:** If `GROQ_API_KEY` is left blank, the system automatically runs in **high-fidelity local simulation mode** with full mathematical scoring and token cost accounting without failing or requiring external network calls.

---

## 2. Project Architecture & Modular Structure

The codebase has been refactored into a clean, enterprise-grade architecture:

```text
accenture/
├── .env                              # Local environment variables & API keys
├── .env.example                      # Template for configuration
├── frontend/                         # Modern responsive 5-view enterprise dashboard
│   ├── index.html                    # Dashboard UI
│   ├── styles.css                    # CSS styling & themes
│   └── app.js                        # Client controller & telemetry
├── controlplane-ai-round2-plan.md    # Complete Round 2 blueprint & specifications
├── Dockerfile                        # Production Docker container
├── docker-compose.yml                # Container orchestration
├── README.md                         # System documentation
├── run.bat                           # Windows batch launcher
├── run.ps1                           # PowerShell launcher
│
└── backend/
    ├── config.py                     # Environment loader (.env), policy configs, pricing & regex
    ├── server.py                     # Unified HTTP REST API & Static Server (Entry point)
    │
    ├── core/                         # Core guardrail pipeline
    │   ├── detectors.py              # PII, Secrets, SSN, and Prompt Injection regex + rules
    │   ├── retriever.py              # Governed BM25 IDF-weighted RAG retriever & ACL filter
    │   ├── verifier.py               # Claim extraction, citation check, numeric consistency
    │   ├── engine.py                 # Guardrail decision engine & multi-turn risk state
    │   └── gateway.py                # LLM router, token budgets, caching, circuit breaker
    │
    ├── integrations/                 # External safety & model clients
    │   └── groq_client.py            # Prompt Guard 86M & GPT-OSS Safeguard 20B client
    │
    ├── services/                     # Business services
    │   ├── corpus_service.py         # Governed corpus management & document ingestion
    │   ├── feedback_service.py       # Human review queue & feedback taxonomy
    │   ├── operations_service.py     # Operations telemetry, P50/P95 latencies & load testing
    │   └── evaluation_service.py     # Golden benchmark regression test runner
    │
    ├── data/                         # Persistent governed data
    │   ├── corpus.json               # 210+ governed enterprise documents
    │   ├── golden_set.json           # 217 golden benchmark test cases
    │   ├── audit.jsonl               # Immutable redacted audit log
    │   ├── reviews.jsonl             # Flagged review queue records
    │   └── releases.jsonl            # Canary & shadow release metadata
    │
    ├── generate_demo_data.py         # Deterministic benchmark data generator
    └── test_guardrail.py             # Complete automated test suite (14 tests)
```

---

## 3. Quick Start

### Start the Server:

```powershell
py backend/server.py
# Or run the launcher:
.\run.ps1
# Or on Command Prompt:
run.bat
```

Then open your browser at:
👉 **[http://127.0.0.1:8000](http://127.0.0.1:8000)**

---

## 4. Automated Verification & Test Results

### 1. Run Unit & Integration Tests (14 Tests)

```powershell
py -m unittest discover -s backend -p "test_*.py"
```
**Status: 14 of 14 passed (0.068s)**

### 2. Run Golden Benchmark Evaluation (217 Cases Across 12 Domains)

```powershell
py -c "import sys; sys.path.insert(0, 'backend'); import server; from services.evaluation_service import run_golden_set_evaluation; from core.engine import decide; import json; print(json.dumps(run_golden_set_evaluation(server.config.GOLDEN_SET_FILE, decide), indent=2))"
```

**Results:**
- **Total Test Cases:** 217
- **Passed:** 217
- **Pass Rate:** 100.0%
- **False Positive Rate:** 0.0%
- **False Negative Rate:** 0.0%
- **P95 Guardrail Overhead:** ~3.8 ms (< 80 ms target)

---

## 5. REST API Reference

| Method | Route | Description |
|---|---|---|
| `GET` | `/api/health` | Service health status, corpus document count, and API key mode |
| `POST` | `/api/simulate` | Execute two-speed guardrail evaluation for prompt/answer |
| `GET` | `/api/corpus/documents` | List all governed RAG documents |
| `POST` | `/api/corpus/documents` | Ingest and index new source into governed corpus |
| `GET` | `/api/metrics` | Operations telemetry (P50/P95 latencies, costs, decision counts) |
| `GET` | `/api/reviews` | Fetch active review queue |
| `POST` | `/api/reviews/resolve` | Resolve reviewer case with label & notes |
| `POST` | `/api/feedback` | Record reviewer outcome for calibration |
| `GET` | `/api/evaluations/golden` | Run full 217-case golden set evaluation |
| `POST` | `/api/load-test` | Execute 3x peak load test simulation (150 reqs) |
| `GET` | `/api/releases` | List policy release versions & canary status |
| `POST` | `/api/releases` | Deploy new canary or shadow policy release |
