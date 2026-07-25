"""
Task Executor
-------------
Executes each planned task by calling the appropriate tools.

Performance architecture:
- TASKS run CONCURRENTLY using asyncio.gather() with a semaphore to cap
  simultaneous Groq API calls (avoids rate-limit errors).
- STEPS within a task run SEQUENTIALLY since later steps may depend on
  earlier step context.
- Per-task timeout prevents a single slow LLM call from stalling all others.
- Error isolation: a failed step/task does not abort the rest of the plan.

Before this change: 5 tasks × 3s each = ~15s sequential
After this change:  5 tasks running together = ~3-5s total
"""
from __future__ import annotations
import asyncio
from typing import Any

from rich.console import Console
from rich.table import Table

from agent.tools.registry import get_tool
from models.schemas import ExecutionPlan, PlannedTask, TaskResult, StepResult

console = Console()

# Max concurrent Groq calls — stay within free-tier rate limits
# Groq free tier: ~30 req/min → 3-4 concurrent is safe
MAX_CONCURRENT_TASKS = 4
TASK_TIMEOUT_SECONDS = 45  # Per-task timeout guard


class Executor:
    """
    Hybrid concurrent/sequential executor with error isolation.

    Tasks run concurrently (asyncio.gather + semaphore).
    Steps within each task run sequentially for context continuity.
    """

    def __init__(self):
        self._semaphore = asyncio.Semaphore(MAX_CONCURRENT_TASKS)

    async def execute_plan(
        self,
        plan: ExecutionPlan,
        collected_data: dict[str, Any],
    ) -> list[TaskResult]:
        """
        Execute all tasks concurrently and return ordered results.

        Args:
            plan: The structured execution plan
            collected_data: Shared dict that accumulates all tool outputs
        """
        console.print(
            f"\n[bold green]>> Executing {len(plan.tasks)} tasks "
            f"(up to {MAX_CONCURRENT_TASKS} concurrent)...[/bold green]\n"
        )

        # Fire all tasks at once, bounded by semaphore
        task_coroutines = [
            self._execute_task_with_timeout(task, collected_data)
            for task in plan.tasks
        ]
        results: list[TaskResult] = await asyncio.gather(*task_coroutines)

        # Sort results back into plan order (gather preserves order, but make explicit)
        results.sort(key=lambda r: r.task_id)

        self._print_summary(results)
        return results

    async def _execute_task_with_timeout(
        self,
        task: PlannedTask,
        collected_data: dict[str, Any],
    ) -> TaskResult:
        """Wrap task execution with semaphore (rate limiting) + timeout."""
        async with self._semaphore:
            try:
                return await asyncio.wait_for(
                    self._execute_task(task, collected_data),
                    timeout=TASK_TIMEOUT_SECONDS,
                )
            except asyncio.TimeoutError:
                console.print(
                    f"  [red]TIMEOUT[/red] Task {task.task_id} '{task.title}' "
                    f"exceeded {TASK_TIMEOUT_SECONDS}s limit"
                )
                return TaskResult(
                    task_id=task.task_id,
                    title=task.title,
                    status="failed",
                    steps=[],
                    summary=f"Timed out after {TASK_TIMEOUT_SECONDS}s",
                )

    async def _execute_task(
        self,
        task: PlannedTask,
        collected_data: dict[str, Any],
    ) -> TaskResult:
        """
        Execute a single task's steps sequentially.
        Steps are sequential so step N+1 can reference step N's output.
        """
        console.print(f"  [cyan]>> Starting:[/cyan] Task {task.task_id} – {task.title}")
        step_results: list[StepResult] = []

        for step in task.steps:
            tool_fn = get_tool(step.tool)
            ctx = {
                "description": f"{task.description} - {step.description}",
                "task_title": task.title,
                "step_description": step.description,
                "collected_data": collected_data,
            }

            try:
                output = await tool_fn(ctx)

                step_result = StepResult(
                    step_id=step.step_id,
                    tool=step.tool,
                    status="success",
                    output=output,
                )

                # Thread-safe dict write (asyncio is single-threaded, so this is safe)
                key = f"task_{task.task_id}_step_{step.step_id}"
                collected_data[key] = {
                    "task_title": task.title,
                    "step_description": step.description,
                    "tool": step.tool,
                    "output": output,
                }

                desc = step.description[:55] + "..." if len(step.description) > 55 else step.description
                console.print(f"    [green]+[/green] [{step.tool}] {desc}")

            except Exception as e:
                step_result = StepResult(
                    step_id=step.step_id,
                    tool=step.tool,
                    status="failed",
                    output=None,
                    error=str(e),
                )
                console.print(f"    [red]x[/red] [{step.tool}] Failed: {str(e)[:70]}")
                # Continue next step — error isolated

            step_results.append(step_result)

        successful = sum(1 for s in step_results if s.status == "success")
        if successful == 0:
            status = "failed"
        elif successful < len(step_results):
            status = "partial"
        else:
            status = "success"

        console.print(f"  [green]Done:[/green] Task {task.task_id} – {task.title} [{status}]")

        return TaskResult(
            task_id=task.task_id,
            title=task.title,
            status=status,
            steps=step_results,
            summary=f"Completed {successful}/{len(step_results)} steps",
        )

    def _print_summary(self, results: list[TaskResult]) -> None:
        table = Table(
            title="Execution Summary",
            show_header=True,
            header_style="bold magenta",
        )
        table.add_column("Task", style="cyan", min_width=25)
        table.add_column("Status", width=12)
        table.add_column("Steps")

        for r in results:
            status_styled = {
                "success": "[green]success[/green]",
                "partial": "[yellow]partial[/yellow]",
                "failed": "[red]failed[/red]",
            }.get(r.status, r.status)
            table.add_row(r.title, status_styled, r.summary)

        console.print()
        console.print(table)
        console.print()


executor = Executor()
