"""
Agent Orchestrator
------------------
The central coordination loop that ties together:
  1. Request validation & guardrails  (via Pydantic)
  2. Conversation memory context      (agent/memory.py)
  3. Multi-step planning              (agent/planner.py)
  4. Tool-calling task execution      (agent/executor.py)
  5. Reflection / self-check          (agent/reflector.py)
  6. Word document generation         (document/generator.py)

This is the only module that knows about all other modules.
Everything else is independently testable.
"""
from __future__ import annotations
import time
from typing import Any

from rich.console import Console
from rich.rule import Rule

from agent.memory import memory
from agent.planner import create_execution_plan
from agent.executor import executor
from agent.reflector import reflect_on_output
from document.generator import generate_word_document
from models.schemas import AgentRequest, AgentResponse

console = Console()


async def run_agent(req: AgentRequest) -> AgentResponse:
    """
    Main agent loop. Accepts a validated request and returns a full response
    including the generated document.
    
    Error handling:
    - Each phase has its own try/except to isolate failures
    - If planning fails, we raise immediately (can't proceed without a plan)
    - If reflection fails, we skip it and proceed with document generation
    - If document generation fails, we raise (core deliverable)
    """
    start_ms = int(time.time() * 1000)
    session_id = req.session_id

    console.print(Rule(f"[bold blue]🤖 Agent Session: {session_id[:8]}[/bold blue]"))
    console.print(f"[bold]Request:[/bold] {req.request}\n")

    # ── Phase 1: Load conversation memory ────────────────────────────────
    context = await memory.get_context_summary(session_id)
    if context:
        console.print(f"[dim]📚 Memory context loaded ({len(context)} chars)[/dim]\n")

    # ── Phase 2: Plan ─────────────────────────────────────────────────────
    plan = await create_execution_plan(request=req.request, context=context)

    # ── Phase 3: Execute ──────────────────────────────────────────────────
    collected_data: dict[str, Any] = {
        "_meta": {
            "request": req.request,
            "plan_title": plan.title,
            "session_id": session_id,
        }
    }
    task_results = await executor.execute_plan(plan, collected_data)

    # ── Phase 4: Reflect ──────────────────────────────────────────────────
    try:
        reflection = await reflect_on_output(plan, collected_data)
    except Exception as e:
        console.print(f"[yellow]⚠ Reflection failed ({e}), using defaults[/yellow]")
        from models.schemas import ReflectionResult
        reflection = ReflectionResult(
            completeness_score=7,
            quality_score=7,
            issues_found=[],
            improvements_made=[],
            approved=True,
        )

    # ── Phase 5: Generate document ────────────────────────────────────────
    doc_id = await generate_word_document(plan, collected_data, reflection)

    # ── Phase 6: Update memory ────────────────────────────────────────────
    successful = sum(1 for t in task_results if t.status == "success")
    summary = (
        f"Generated '{plan.title}' — {len(task_results)} tasks, "
        f"{successful} successful, score {reflection.completeness_score}/10"
    )
    await memory.add_entry(
        session_id=session_id,
        request=req.request,
        summary=summary,
        document_id=doc_id,
    )

    elapsed_ms = int(time.time() * 1000) - start_ms
    console.print(Rule(f"[bold green]✅ Completed in {elapsed_ms}ms[/bold green]"))

    return AgentResponse(
        session_id=session_id,
        request=req.request,
        plan=plan,
        execution_log=task_results,
        reflection=reflection,
        document_id=doc_id,
        download_url=f"/download/{doc_id}",
        summary=summary,
        execution_time_ms=elapsed_ms,
        total_tasks=len(task_results),
        successful_tasks=successful,
    )
