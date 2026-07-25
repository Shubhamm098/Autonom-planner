# 🤖 Autonomous AI Agent

A production-quality autonomous AI agent that accepts natural language business requests, autonomously plans and executes multi-step tasks using specialized tools, performs a quality self-check, and generates a polished Microsoft Word `.docx` document.

**Built for**: Python AI Engineer Technical Assessment
**Time to build**: ~55 minutes
**LLM**: Groq (llama-3.3-70b-versatile) — Free tier

---

## Architecture

```
User Request (JSON)
      │
      ▼
┌─────────────────────────────────────┐
│        FastAPI (main.py)            │
│  POST /agent  GET /download  etc.   │
└──────────────────┬──────────────────┘
                   │
                   ▼
┌─────────────────────────────────────┐
│      Agent Orchestrator             │
│  1. Guardrails  (Pydantic v2)       │
│  2. Memory      (session TTL store) │
│  3. Planner     (LLM → JSON plan)   │
│  4. Executor    (10 tools, isolated)│
│  5. Reflector   (self-check + patch)│
│  6. Doc Gen     (python-docx)       │
└──────────────────┬──────────────────┘
                   │
                   ▼
     Groq API (llama-3.3-70b-versatile)
```

---

## Engineering Improvements Implemented

### 1. Multi-Step Planning (Primary)
The agent first prompts the LLM to produce a **structured JSON task plan** before any execution begins. This forces systematic reasoning, eliminates hallucinated steps, and produces a traceable audit trail.

### 2. Reflection / Self-Check
After execution, a second LLM pass **reviews its own outputs**, scores completeness (1–10) and quality (1–10), and auto-patches low-quality results. This quality gate runs before document generation.

### 3. Retry & Fallback Logic
Every LLM call has exponential-backoff retry (up to 3 attempts) with a fallback to simpler prompts if JSON parsing fails.

### 4. Conversation Memory
Session-based in-memory store with TTL expiry maintains context across multiple requests in the same session.

### 5. Input Validation & Guardrails
Pydantic v2 blocks prompt injection patterns and enforces request length constraints.

### 6. Error Isolation
Per-step error handling ensures a failing tool call doesn't abort the entire plan — partial results still flow to the document generator.

---

## Quick Start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure
```bash
cp .env.example .env
# Edit .env and set your GROQ_API_KEY
# Get a free key at: https://console.groq.com/
```

### 3. Run the server
```bash
uvicorn main:app --reload
```

### 4. Open Swagger UI
Navigate to: http://localhost:8000/docs

### 5. Run the test suite
```bash
python test_agent.py
```

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/agent` | Submit a natural language request |
| `GET` | `/download/{doc_id}` | Download the generated `.docx` |
| `GET` | `/history/{session_id}` | Get session conversation history |
| `DELETE` | `/history/{session_id}` | Clear session history |
| `GET` | `/health` | Health check |
| `GET` | `/` | API info + available tools |
| `GET` | `/sessions/stats` | Active session count |

### POST /agent

**Request:**
```json
{
  "request": "Create a project plan for launching a mobile e-commerce app in Q3 2025",
  "session_id": "optional-uuid-for-memory-continuity"
}
```

**Response:**
```json
{
  "session_id": "...",
  "request": "...",
  "plan": {
    "title": "Q3 2025 Mobile E-Commerce Launch Plan",
    "objective": "...",
    "assumptions": [...],
    "document_type": "project_plan",
    "tasks": [...]
  },
  "execution_log": [...],
  "reflection": {
    "completeness_score": 9,
    "quality_score": 8,
    "approved": true
  },
  "document_id": "uuid",
  "download_url": "/download/uuid",
  "summary": "...",
  "execution_time_ms": 12450,
  "total_tasks": 5,
  "successful_tasks": 5
}
```

---

## Available Tools

| Tool | Purpose |
|------|---------|
| `research` | Knowledge-base research and findings |
| `data_analysis` | Business metrics and KPI analysis |
| `financial_calc` | ROI, budget, and financial projections |
| `content_writer` | Professional business prose |
| `market_analysis` | Market sizing and segmentation |
| `risk_assessment` | Risk identification and mitigation |
| `timeline_builder` | Project phases and milestones |
| `kpi_generator` | Success metrics definition |
| `competitive_analysis` | Competitive landscape mapping |
| `executive_summary` | C-suite level summaries |

---

## Test Cases

### Test 1 – Standard Business Request
```
"Create a comprehensive project plan for launching a mobile e-commerce 
application in Q3 2025, targeting millennials in Southeast Asia. Include 
timeline, budget, KPIs, and risk assessment."
```

**Expected behavior**: Agent identifies clear scope, creates 5–6 tasks, executes all tools, generates a `project_plan` document.

### Test 2 – Complex / Ambiguous Request
```
"We need to expand. Help."
```

**Expected behavior**: Agent detects ambiguity → states assumptions (industry, geography, expansion type) → creates an `expansion_strategy` document with market analysis, competitive landscape, and financial projections.

---

## Project Structure

```
autonomous-agent/
├── main.py                    # FastAPI entrypoint
├── config.py                  # Settings (env-based)
├── requirements.txt
├── test_agent.py              # Demo test client
├── .env                       # Your API keys
├── agent/
│   ├── orchestrator.py        # Main agent loop
│   ├── planner.py             # Multi-step LLM planner
│   ├── executor.py            # Task executor (error-isolated)
│   ├── reflector.py           # Self-check quality gate
│   ├── memory.py              # Session memory with TTL
│   ├── llm_client.py          # Groq client with retry logic
│   └── tools/
│       ├── registry.py        # 10 specialized tool functions
├── document/
│   └── generator.py           # python-docx document builder
├── models/
│   └── schemas.py             # Pydantic v2 request/response models
└── outputs/                   # Generated .docx files (auto-created)
```

---

## Get a Free Groq API Key

1. Go to https://console.groq.com/
2. Sign up (free, no credit card required)
3. Create an API key
4. Add it to your `.env` file

---

## Engineering Tradeoffs

**Autonomous Planning vs. Deterministic Workflows**

The agent uses LLM-generated plans (autonomous) rather than hardcoded task sequences (deterministic). 

*Pros*: Handles any request type without code changes, adapts to ambiguous inputs, produces contextually appropriate document types.

*Cons*: Plans can vary between runs, LLM latency adds overhead, harder to guarantee identical outputs for testing.

*Decision*: For a general-purpose agent, autonomy wins. For a specific-purpose pipeline (e.g., always generating meeting minutes), deterministic is better.
