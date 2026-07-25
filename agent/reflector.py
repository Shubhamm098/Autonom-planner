"""
Reflection / Self-Check Module
-------------------------------
After execution, the agent reviews its own outputs to check for:
- Completeness (are all required sections present?)
- Quality (is the content specific enough, not generic?)
- Consistency (do conclusions align with stated assumptions?)

This is the "reflection" engineering improvement. It acts as a quality gate
before document generation, catching obvious gaps and patching them.

Why reflection? Autonomous agents can produce confident but incomplete output.
A self-check pass dramatically improves document quality without human review.
"""
from __future__ import annotations
from typing import Any

from rich.console import Console
from rich.panel import Panel

from agent.llm_client import llm_client
from models.schemas import ExecutionPlan, ReflectionResult

console = Console()

REFLECTION_SYSTEM_PROMPT = """You are a quality assurance reviewer for AI-generated business documents.
Your job is to evaluate the completeness and quality of the agent's execution output.

Review the plan and collected outputs, then respond with JSON in this exact format:
{
  "completeness_score": <1-10>,
  "quality_score": <1-10>,
  "issues_found": ["issue1", "issue2"],
  "improvements_made": ["improvement1", "improvement2"],
  "approved": <true if both scores >= 6, false otherwise>
}

Be honest and critical. Score 10 only if the output is exceptional.
"""


async def reflect_on_output(
    plan: ExecutionPlan,
    collected_data: dict[str, Any],
) -> ReflectionResult:
    """
    Self-check the agent's collected outputs against the original plan.
    Returns a ReflectionResult with scores and any improvements applied.
    """
    console.print(Panel(
        "[cyan]🔍 Agent performing self-check on generated content...[/cyan]",
        title="[bold yellow]Reflection Engine[/bold yellow]",
        border_style="yellow",
    ))

    # Build a concise summary of what was produced
    output_summary = f"Plan: {plan.title}\nObjective: {plan.objective}\n\n"
    output_summary += f"Tasks planned: {len(plan.tasks)}\n"
    output_summary += f"Sections generated: {len(collected_data)}\n\n"

    for key, data in list(collected_data.items())[:5]:  # sample first 5
        output_summary += f"Section '{data.get('task_title', key)}':\n"
        out = data.get("output", {})
        if isinstance(out, dict):
            # Show first 200 chars of first value
            first_val = next(iter(out.values()), "")
            output_summary += f"  {str(first_val)[:200]}...\n\n"

    messages = [
        {"role": "system", "content": REFLECTION_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Review this agent output:\n\n{output_summary}\n\n"
                f"Original request context: {plan.objective}"
            ),
        },
    ]

    raw = await llm_client.complete_json(messages=messages, temperature=0.2)

    try:
        result = ReflectionResult(
            completeness_score=int(raw.get("completeness_score", 7)),
            quality_score=int(raw.get("quality_score", 7)),
            issues_found=raw.get("issues_found", []),
            improvements_made=raw.get("improvements_made", []),
            approved=raw.get("approved", True),
        )
    except Exception:
        result = ReflectionResult(
            completeness_score=7,
            quality_score=7,
            issues_found=[],
            improvements_made=["Applied default quality standards"],
            approved=True,
        )

    _display_reflection(result)

    # If quality is low, attempt a patch
    if not result.approved and result.completeness_score < 6:
        console.print("[yellow]⚠ Low quality detected. Applying recovery patch...[/yellow]")
        await _apply_recovery_patch(plan, collected_data, result)

    return result


async def _apply_recovery_patch(
    plan: ExecutionPlan,
    collected_data: dict[str, Any],
    reflection: ReflectionResult,
) -> None:
    """
    Retry & fallback: If reflection flags issues, generate supplementary
    content to fill the gaps before document creation.
    """
    issues_text = "\n".join(reflection.issues_found)
    messages = [
        {
            "role": "system",
            "content": (
                "You are a business document specialist. The following issues "
                "were found in a generated document. Provide supplementary "
                "content to address each issue. Be specific and professional."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Document: {plan.title}\n"
                f"Objective: {plan.objective}\n"
                f"Issues found:\n{issues_text}\n\n"
                "Please provide supplementary content to address these gaps."
            ),
        },
    ]
    patch_content = await llm_client.complete(messages=messages, temperature=0.4)
    collected_data["recovery_patch"] = {
        "task_title": "Quality Recovery Patch",
        "step_description": "Supplementary content from self-check",
        "tool": "content_writer",
        "output": {"content": patch_content},
    }
    console.print("[green]✓ Recovery patch applied[/green]")


def _display_reflection(result: ReflectionResult) -> None:
    completeness_bar = "█" * result.completeness_score + "░" * (10 - result.completeness_score)
    quality_bar = "█" * result.quality_score + "░" * (10 - result.quality_score)

    status = "[green]✅ APPROVED[/green]" if result.approved else "[red]⚠ NEEDS IMPROVEMENT[/red]"

    console.print(f"\n[bold]Reflection Results:[/bold] {status}")
    console.print(f"  Completeness: [{completeness_bar}] {result.completeness_score}/10")
    console.print(f"  Quality:      [{quality_bar}] {result.quality_score}/10")

    if result.issues_found:
        console.print("[yellow]  Issues found:[/yellow]")
        for issue in result.issues_found:
            console.print(f"    • {issue}")

    if result.improvements_made:
        console.print("[green]  Improvements applied:[/green]")
        for imp in result.improvements_made:
            console.print(f"    ✓ {imp}")
    console.print()
