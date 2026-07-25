"""
Multi-Step Planner
------------------
Converts a natural language request into a structured execution plan using
the LLM. Handles ambiguous requests by making explicit assumptions and
documenting them transparently.

Engineering choice: Multi-step planning was selected as the core improvement
because it forces the agent to reason before acting — reducing hallucination
and ensuring all required document sections are planned upfront.
"""
from __future__ import annotations
import json

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from agent.llm_client import llm_client
from models.schemas import ExecutionPlan, PlannedTask, TaskStep

console = Console()

PLANNING_SYSTEM_PROMPT = """You are an expert AI project planner. Your job is to:
1. Analyze the user's request (which may be vague or ambiguous)
2. Identify any missing information and state your assumptions clearly
3. Create a detailed, numbered task plan to fulfill the request
4. Specify which tool each step will use

You MUST respond with valid JSON in exactly this structure:
{
  "title": "Short document title",
  "objective": "Clear objective statement",
  "assumptions": ["assumption1", "assumption2"],
  "document_type": "one of: business_report | project_plan | proposal | meeting_minutes | technical_design | sop | product_spec | market_analysis | expansion_strategy",
  "tasks": [
    {
      "task_id": 1,
      "title": "Task title",
      "description": "What this task accomplishes",
      "priority": "high|medium|low",
      "steps": [
        {
          "step_id": 1,
          "description": "Specific action to take",
          "tool": "one of: research|data_analysis|financial_calc|content_writer|market_analysis|risk_assessment|timeline_builder|kpi_generator|competitive_analysis|executive_summary",
          "expected_output": "What output this step produces"
        }
      ]
    }
  ]
}

Rules:
- Create 3-7 tasks, each with 1-4 steps
- For ambiguous requests, make REASONABLE business assumptions
- Always include an executive summary task
- Document type should match the request intent
- Be specific and actionable
"""


async def create_execution_plan(
    request: str,
    context: str = "",
) -> ExecutionPlan:
    """
    Generate a structured multi-step execution plan for the given request.
    
    Args:
        request: Natural language user request
        context: Optional session context from conversation memory
    """
    console.print(Panel(
        f"[cyan]🧠 Planning execution for:[/cyan]\n[white]{request}[/white]",
        title="[bold blue]Multi-Step Planner[/bold blue]",
        border_style="blue",
    ))

    user_content = f"User request: {request}"
    if context:
        user_content = f"{context}\n\n{user_content}"

    messages = [
        {"role": "system", "content": PLANNING_SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]

    raw_plan = await llm_client.complete_json(messages=messages, temperature=0.2)

    if not raw_plan:
        # Fallback: minimal plan
        console.print("[yellow]⚠ Using fallback plan structure[/yellow]")
        raw_plan = _fallback_plan(request)

    plan = _parse_plan(raw_plan, request)
    _display_plan(plan)
    return plan


def _parse_plan(data: dict, request: str) -> ExecutionPlan:
    """Parse and validate the LLM-returned plan dict into schema objects."""
    try:
        tasks = []
        for t in data.get("tasks", []):
            steps = []
            for s in t.get("steps", []):
                steps.append(TaskStep(
                    step_id=s.get("step_id", 1),
                    description=s.get("description", ""),
                    tool=s.get("tool", "content_writer"),
                    expected_output=s.get("expected_output", ""),
                ))
            tasks.append(PlannedTask(
                task_id=t.get("task_id", 1),
                title=t.get("title", "Task"),
                description=t.get("description", ""),
                priority=t.get("priority", "medium"),
                steps=steps,
            ))

        return ExecutionPlan(
            title=data.get("title", "Business Document"),
            objective=data.get("objective", request),
            assumptions=data.get("assumptions", []),
            document_type=data.get("document_type", "business_report"),
            tasks=tasks,
        )
    except Exception as e:
        console.print(f"[red]Plan parsing error: {e}[/red]")
        return ExecutionPlan(
            title="Business Analysis",
            objective=request,
            assumptions=["Assuming standard business context"],
            document_type="business_report",
            tasks=[
                PlannedTask(
                    task_id=1,
                    title="Generate Report",
                    description="Create comprehensive business report",
                    priority="high",
                    steps=[
                        TaskStep(
                            step_id=1,
                            description="Research and analyze",
                            tool="research",
                            expected_output="Analysis content",
                        )
                    ],
                )
            ],
        )


def _fallback_plan(request: str) -> dict:
    return {
        "title": "Business Analysis Report",
        "objective": request,
        "assumptions": ["Assuming standard business environment", "Using industry best practices"],
        "document_type": "business_report",
        "tasks": [
            {
                "task_id": 1,
                "title": "Situation Analysis",
                "description": "Analyze current situation and requirements",
                "priority": "high",
                "steps": [
                    {
                        "step_id": 1,
                        "description": "Research relevant information",
                        "tool": "research",
                        "expected_output": "Key findings and data points",
                    }
                ],
            },
            {
                "task_id": 2,
                "title": "Strategic Recommendations",
                "description": "Develop actionable recommendations",
                "priority": "high",
                "steps": [
                    {
                        "step_id": 1,
                        "description": "Generate strategic options",
                        "tool": "content_writer",
                        "expected_output": "Strategic recommendations",
                    }
                ],
            },
            {
                "task_id": 3,
                "title": "Executive Summary",
                "description": "Write executive summary",
                "priority": "medium",
                "steps": [
                    {
                        "step_id": 1,
                        "description": "Synthesize findings into executive summary",
                        "tool": "executive_summary",
                        "expected_output": "Executive summary text",
                    }
                ],
            },
        ],
    }


def _display_plan(plan: ExecutionPlan) -> None:
    """Rich-formatted plan display for the console."""
    table = Table(title=f"📋 {plan.title}", show_header=True, header_style="bold magenta")
    table.add_column("#", style="dim", width=4)
    table.add_column("Task", style="cyan", min_width=25)
    table.add_column("Priority", style="yellow", width=10)
    table.add_column("Steps", style="green", width=6)

    for task in plan.tasks:
        priority_emoji = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(task.priority, "🟡")
        table.add_row(
            str(task.task_id),
            task.title,
            f"{priority_emoji} {task.priority}",
            str(len(task.steps)),
        )

    console.print(table)

    if plan.assumptions:
        console.print("[bold yellow]📌 Assumptions:[/bold yellow]")
        for a in plan.assumptions:
            console.print(f"  • {a}")
    console.print()
