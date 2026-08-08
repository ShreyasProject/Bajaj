# Bajaj Finserv GenAI Assessment — Part 1: Loan Account Conversational Assistant

An **authenticated AI loan assistant** where a Bajaj Finserv customer logs in and asks
questions about **their own loan account** using **text or voice**. Answers are grounded
**deterministically** in the provided `Customer_Data_.csv` — the LLM is used only for
conversational explanations, not for retrieving loan data.

---

## Architecture

```
Customer
  → Login (Mobile + Mock OTP)
  → JWT Session
  → Text or Voice Query
  → Faster-Whisper (if voice)
  → Intent Detection (rule-based)
  → Redis Cache (fallback: in-memory)
  → SQLite Customer Lookup (indexed)
  → Business Logic
  → Template Response
  → LLM Fallback (only for complex explanations)
  → JSON Response
```

### Why deterministic retrieval?

Structured customer data is retrieved from SQLite using the **customer identity from the
JWT** — never from the prompt. This:

- **Prevents horizontal privilege escalation** (a customer can only read their own loan).
- **Saves tokens** — deterministic intents (EMI, balance, status…) return template answers
  with `token_usage = 0`.
- **Keeps latency low** — a cache hit bypasses both SQLite and the LLM.
- **Ensures explainability** — every answer is traceable to an exact template/query.

### When is the LLM used?

Only for intents that need explanation or conversation: repayment explanations, summaries,
follow-up questions, and multilingual responses. The LLM receives **minimal structured
context only** — never the full customer record.

---

## Tech Stack

| Layer          | Tool                                                        |
| -------------- | ----------------------------------------------------------- |
| Web framework  | FastAPI (Python 3.11+)                                       |
| Auth           | Mobile login, mock OTP, JWT (PyJWT)                          |
| Database       | SQLite loaded from CSV at startup (repo abstraction)          |
| Cache          | Redis via Docker; falls back to in-process TTL cache          |
| Speech-to-text | Faster-Whisper (local/offline)                                |
| LLM            | Pluggable provider (OpenAI / Gemini / mock)                   |
| Observability  | Prometheus metrics + structlog structured, PII-safe logging   |

---

## Project Structure

```
loan_assistant/
  app/
    api/            # FastAPI routers (auth, customer, loan, system)
    auth/           # OTP + JWT security, current-customer dependency
    cache/          # Redis cache with in-memory fallback
    database/       # SQLite connection + CSV loader
    repositories/   # Repository abstraction (SQLite impl)
    loan/           # LoanService business logic + template responses
    speech/         # Faster-Whisper transcriber
    llm/            # Pluggable provider + prompt builders
    observability/  # Prometheus metrics + structured logging
    middleware/     # Correlation ID, rate limiting, PII-safe, error handling
    models/         # Domain entities (Customer, LoanRecord)
    schemas/        # Pydantic request/response models
    utils/          # PII masking + timer
  tests/            # pytest unit tests
  data/
    Customer_Data_.csv
  main.py
  requirements.txt
  docker-compose.yml
  README.md
```

---

## Getting Started

### 1. Start Redis (via Docker)

```bash
cd loan_assistant
docker compose up -d redis
```

If Redis is not available, the app **automatically falls back** to an in-process cache, so
you can run without Docker too.

### 2. Create a virtual environment and install dependencies

```bash
cd loan_assistant
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp .env.example .env
# edit as needed (JWT_SECRET, etc.)
```

### 4. Run the server

```bash
uvicorn main:app --reload --port 8000
```

API docs: <http://localhost:8000/docs>
Metrics: <http://localhost:8000/metrics>
Health:  <http://localhost:8000/health>

### 5. Run tests

```bash
pytest -q
```

---

## API Endpoints

| Method | Endpoint            | Auth   | Description                          |
| ------ | ------------------- | ------ | ------------------------------------ |
| POST   | `/auth/login`       | —      | Verify mobile exists, issue mock OTP  |
| POST   | `/auth/verify-otp`  | —      | Verify OTP, issue JWT                 |
| POST   | `/auth/logout`      | Bearer | Logout (stateless token discard)      |
| GET    | `/customer/profile` | Bearer | Profile + all loans                   |
| POST   | `/loan/chat`        | Bearer | Ask a text question about your loan   |
| POST   | `/loan/voice-query` | Bearer | Ask via audio (Faster-Whisper)        |
| GET    | `/metrics`          | —      | Prometheus metrics                    |
| GET    | `/health`           | —      | Health + cache hit ratio              |

### Example flow

```bash
# 1. Login
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"mobile_no":"9625095466"}'

# 2. Verify OTP (mock OTP = 123456)
curl -X POST http://localhost:8000/auth/verify-otp \
  -H "Content-Type: application/json" \
  -d '{"mobile_no":"9625095466","otp":"123456"}'
# → {"access_token":"...", "customer_id":"C...", "name":"Karthik Reddy", ...}

# 3. Ask a deterministic question (note: uses YOUR token)
curl -X POST http://localhost:8000/loan/chat \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"query":"What is my EMI?"}'
# → {"answer":"Your monthly EMI is ₹1,345,942.","intent":"EMI","latency_ms":12,"token_usage":0,...}
```

---

## Standard Response Format

Every `/loan/*` response returns:

```json
{
  "answer": "...",
  "intent": "EMI",
  "latency_ms": 12,
  "token_usage": 0,
  "request_id": "8f9c2b...",
  "cache_hit": false,
  "source": "deterministic"
}
```

**Deterministic responses always report `token_usage = 0`.**

---

## Intent Classification

A rule-based (regex) classifier runs in microseconds and maps queries to intents:

`EMI`, `BALANCE`, `TENURE`, `STATUS`, `INTEREST`, `LOAN_AMOUNT`, `DISBURSEMENT`,
`PAYMENT_HISTORY`, `DPD`, `SUMMARY`, `PREPAYMENT`, `PROFILE`, `COMPLEX`.

Deterministic intents are answered with templates and never call the LLM.

---

## Security

- **JWT authentication** on all protected routes.
- **Row-level customer isolation**: identity always comes from the JWT; any customer
  name/LAN/mobile inside the prompt is ignored.
- **Input validation** via Pydantic (mobile width, query length, OTP format).
- **Rate limiting** middleware (in-memory sliding window; Redis-ready in production).
- **PII-safe logging** — mobile numbers, LANs, and identities are masked in logs.
- **No hardcoded secrets** — configuration is environment-driven (`.env`).
- **Secure error handling** — centralised middleware returns sanitised JSON.

### Example masking logic

`9625095466` → `96****5466` appears in logs; raw numbers are never logged.

---

## Observability

Prometheus metrics track:

- API latency (`http_request_duration_seconds`)
- Database latency (`db_query_duration_seconds`)
- Cache hit/miss counters and hit ratio
- Token usage (`llm_tokens_total`)
- Auth failures (`auth_failures_total`)
- Request counts and error rate

Structured logs include a correlation `request_id` per request.

---

## Repository Abstraction

```
repositories/
  customer_repository.py        # abstract interface
  sqlite_customer_repository.py # SQLite implementation
```

> "For the prototype I used SQLite loaded from the CSV, but the repository
> abstraction allows migrating to PostgreSQL without touching business logic."

---

## Future Integration (Parts 2 & 3)

The module boundaries are intentionally clean so this project can extend to:

- **Part 2 — Mutual Fund Cross-Sell Engine**: add a `crosssell/` module and an eligibility
  scorer; the query router already separates concerns.
- **Part 3 — RAG-Based Mutual Fund Knowledge Assistant**: add a `rag/` module for
  grounding answers from the factsheet; reuse `observability`, `cache`, and `llm` layers.

All services depend on interfaces (repository, cache, LLM provider), so adding new
domains does not require changes to existing business logic.

---

## Design Decisions Summary

| Decision                      | Rationale                                                        |
| ----------------------------- | ----------------------------------------------------------------- |
| Rule-based intent detection   | Microsecond latency; no LLM for common queries                    |
| Redis + in-memory fallback    | Fast + runnable without external infra                            |
| SQLite loaded from CSV        | Single source of truth; indexed queries; no CSV scan per request  |
| Repository abstraction        | Migration path to PostgreSQL                                      |
| Template responses first      | `token_usage = 0` for deterministic intents                       |
| LLM only with minimal context | Low token usage; grounded, explainable answers                    |
| JWT-scoped identity           | Prevents horizontal privilege escalation                          |

