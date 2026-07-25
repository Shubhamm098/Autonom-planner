"""
Autonomous AI Agent – FastAPI Application
=========================================
Entry point for the REST API. Exposes:

  POST /agent          – Submit a natural language request
  GET  /download/{id}  – Download the generated .docx file
  GET  /history/{sid}  – Retrieve session conversation history
  GET  /health         – Health check
  GET  /               – API info and available tools

Engineering highlights:
  ✓ Multi-step autonomous planning (LLM generates its own task plan)
  ✓ Tool-calling execution (10 specialized tools)
  ✓ Reflection / self-check with quality scoring
  ✓ Conversation memory with TTL-based session management
  ✓ Retry & fallback logic in the LLM client
  ✓ Input validation & guardrails (Pydantic v2)
  ✓ Error isolation per task step (partial failures don't abort)
  ✓ Professional .docx document generation (python-docx)
"""
from __future__ import annotations
import os
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import ValidationError
from rich.console import Console

from agent.orchestrator import run_agent
from agent.memory import memory
from agent.tools.registry import list_tools
from models.schemas import (
    AgentRequest,
    AgentResponse,
    HealthResponse,
    SessionHistory,
)
from config import settings

console = Console()


# ---------------------------------------------------------------------------
# Lifespan (startup / shutdown)
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create output directory on startup."""
    os.makedirs(settings.output_dir, exist_ok=True)
    console.print(
        f"\n[bold green]>> Autonomous AI Agent started[/bold green]\n"
        f"  Model:   [cyan]{settings.groq_model}[/cyan]\n"
        f"  Tools:   [cyan]{len(list_tools())} available[/cyan]\n"
        f"  Outputs: [cyan]{settings.output_dir}[/cyan]\n"
    )
    yield
    console.print("[dim]Agent shutting down...[/dim]")


# ---------------------------------------------------------------------------
# App instantiation
# ---------------------------------------------------------------------------

app = FastAPI(
    title=settings.app_title,
    version=settings.app_version,
    description=(
        "An autonomous AI agent that accepts natural language business requests, "
        "creates its own task plan, executes each step using specialized tools, "
        "performs a quality self-check, and generates a polished Word document."
    ),
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/", response_model=dict, tags=["Info"])
async def root():
    """API overview with available tools and capabilities."""
    return {
        "service": settings.app_title,
        "version": settings.app_version,
        "model": settings.groq_model,
        "tools": list_tools(),
        "capabilities": [
            "Multi-step autonomous planning",
            "Tool-calling task execution",
            "Reflection / self-check",
            "Conversation memory (session-based)",
            "Word document generation (.docx)",
            "Retry & fallback logic",
            "Input validation & guardrails",
        ],
        "endpoints": {
            "POST /agent": "Submit a natural language request",
            "GET /download/{doc_id}": "Download generated Word document",
            "GET /history/{session_id}": "Get session conversation history",
            "GET /health": "Health check",
        },
    }


@app.get("/health", response_model=HealthResponse, tags=["Info"])
async def health():
    """Service health check."""
    return HealthResponse(
        status="healthy",
        version=settings.app_version,
        model=settings.groq_model,
        tools_available=list_tools(),
    )


@app.post(
    "/agent",
    response_model=AgentResponse,
    tags=["Agent"],
    summary="Submit a natural language request to the autonomous agent",
    responses={
        200: {"description": "Agent completed successfully"},
        400: {"description": "Invalid request (validation failed or blocked content)"},
        500: {"description": "Agent execution error"},
    },
)
async def agent_endpoint(request: AgentRequest):
    """
    Submit a natural language request. The agent will:
    
    1. **Validate** the request (guardrails)
    2. **Load** conversation memory for the session
    3. **Plan** a multi-step execution strategy (LLM)
    4. **Execute** each task using specialized tools
    5. **Reflect** on output quality and self-correct
    6. **Generate** a professional Word document
    7. **Return** the full execution trace + download link
    
    **Example requests:**
    - `"Create a project plan for launching a mobile e-commerce app in Q3 2025"`
    - `"We need to expand. Help."`
    - `"Write a business proposal for an AI-powered HR platform"`
    - `"Create meeting minutes for a quarterly review"`
    """
    try:
        response = await run_agent(request)
        return response
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        # LLM connectivity issue
        raise HTTPException(
            status_code=503,
            detail=f"LLM service unavailable: {str(e)}",
        )
    except Exception as e:
        console.print(f"[red]Unexpected error: {e}[/red]")
        raise HTTPException(status_code=500, detail=f"Agent error: {str(e)}")


@app.get(
    "/download/{doc_id}",
    tags=["Documents"],
    summary="Download the generated Word document",
)
async def download_document(doc_id: str):
    """
    Download a previously generated Word document by its ID.
    
    The document ID is returned in the `/agent` response as `document_id`.
    """
    # Sanitize: only allow UUID-like names to prevent path traversal
    if not doc_id.replace("-", "").isalnum() or len(doc_id) > 36:
        raise HTTPException(status_code=400, detail="Invalid document ID")

    filepath = os.path.join(settings.output_dir, f"{doc_id}.docx")
    if not os.path.exists(filepath):
        raise HTTPException(
            status_code=404,
            detail=f"Document '{doc_id}' not found. It may have been cleaned up.",
        )

    return FileResponse(
        path=filepath,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=f"agent-document-{doc_id[:8]}.docx",
        headers={"Content-Disposition": f'attachment; filename="agent-document-{doc_id[:8]}.docx"'},
    )


@app.get(
    "/history/{session_id}",
    response_model=SessionHistory,
    tags=["Memory"],
    summary="Retrieve conversation history for a session",
)
async def get_history(session_id: str):
    """
    Retrieve the conversation history for a given session ID.
    
    History is maintained in-memory with a TTL of 60 minutes.
    Use the same `session_id` across requests to maintain context.
    """
    history = await memory.get_history(session_id)
    return history


@app.delete(
    "/history/{session_id}",
    tags=["Memory"],
    summary="Clear conversation history for a session",
)
async def clear_history(session_id: str):
    """Clear all history for a session (useful for testing)."""
    await memory.clear_session(session_id)
    return {"message": f"Session {session_id} cleared", "status": "ok"}


@app.get("/sessions/stats", tags=["Info"])
async def session_stats():
    """Returns the number of active sessions in memory."""
    return {
        "active_sessions": memory.active_sessions,
        "ttl_minutes": settings.session_ttl_minutes,
    }


# ---------------------------------------------------------------------------
# Global exception handler
# ---------------------------------------------------------------------------

@app.exception_handler(ValidationError)
async def validation_exception_handler(request, exc):
    return JSONResponse(
        status_code=422,
        content={
            "error": "Validation Error",
            "detail": exc.errors(),
            "hint": "Ensure 'request' is a non-empty string (5-2000 chars) without disallowed content.",
        },
    )
